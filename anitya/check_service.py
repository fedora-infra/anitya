#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# This file is part of the Anitya project.
# Copyright (C) 2018  Red Hat, Inc.
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program; if not, write to the Free Software
# Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301  USA
"""
This is a service that is checking for new releases in projects added to Anitya.
"""

import logging
import os
import signal
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from threading import Lock
from time import sleep

import arrow
import sqlalchemy as sa
from ordered_set import OrderedSet

from anitya import app
from anitya.db import db, models
from anitya.config import config
from anitya.lib import utilities
from anitya.lib.exceptions import AnityaException, RateLimitException

_log = logging.getLogger("anitya")

# Wait time used between runs
WAIT_TIME = 300


class Checker:
    """
    This class is handling the checks for new releases.

    Attributes:
        error_counter (int): Number of errors in current run
        error_counter_lock (`Lock`): Lock for `error_counter`
        ratelimit_counter (int): Number of projects that were not check because
            of the rate limit
        ratelimit_counter_lock (`Lock`): Lock for `ratelimit_counter`
        success_counter (int): Number of projects successfully checked.
        success_counter_lock (`Lock`): Lock for `success_counter`
        ratelimit_queue (dict of str:list(int)): Queue that contains
            every project that wasn't check when ratelimit was reached. The key is
            backend that reached the rate limit and the value is list of projects
        ratelimit_queue_lock (`Lock`): Lock for `ratelimit_queue`
        blacklist_dict (dict of str:`datetime`): Blacklisted backends, key is name of
            the ratelimited backend and value is `datetime` object containing time when
            ratelimit will be reset
        blacklist_dict_lock (`Lock`): Lock for `blacklist_dict`
    """

    def __init__(self):
        """
        Constructor for Checker class.
        """
        self.error_counter_lock = Lock()
        self.error_counter = 0
        self.ratelimit_counter_lock = Lock()
        self.ratelimit_counter = 0
        self.success_counter_lock = Lock()
        self.success_counter = 0
        self.ratelimit_queue_lock = Lock()
        self.ratelimit_queue = {}
        self.blacklist_dict_lock = Lock()
        self.blacklist_dict = {}
        _log.debug("Checker class initialized")
        self.flask_app = app.create(config)

    def update_project(self, project_id: int) -> None:
        """
        Check for updates on the specified project.

        Args:
            project_id: Id of project to check
        """
        with self.flask_app.app_context():
            stmt = sa.select(models.Project).filter(models.Project.id == project_id)
            project = db.session.scalars(stmt).one()
            if project.archived:
                _log.debug("Skipping archived project %s", project.name)
                db.session.close()
                return
            if project.backend in self.blacklist_dict:
                if arrow.now("UTC").datetime < self.blacklist_dict[project.backend]:
                    self.blacklist_project(
                        project, self.blacklist_dict[project.backend]
                    )
                    _log.info(
                        "%s: Backend is blacklisted. Rescheduling to %s",
                        project.name,
                        self.blacklist_dict[project.backend],
                    )
                    project.next_check = self.blacklist_dict[project.backend]
                    db.session.add(project)
                    db.session.commit()
                    return
                else:
                    with self.blacklist_dict_lock:
                        self.blacklist_dict.pop(project.backend)
            try:
                _log.debug("Checking project %s", project.name)
                utilities.check_project_release(project, db.session)
                _log.debug("Project check complete %s", project.name)
            except RateLimitException as err:
                self.blacklist_project(project, err.reset_time)
                return
            except AnityaException as err:
                _log.info("%s : %s", project.name, str(err))
                with self.error_counter_lock:
                    self.error_counter += 1
                if self.is_delete_candidate(project):
                    db.session.delete(project)
                    utilities.publish_message(
                        project=project.__json__(),
                        topic="project.remove",
                        message=dict(agent="anitya", project=project.name),
                    )
                    db.session.commit()
                db.session.close()
                return
            finally:
                db.session.close()

            with self.success_counter_lock:
                self.success_counter += 1

    def is_delete_candidate(self, project: models.Project) -> bool:
        """
        Check if this project is a candidate for deletion. Project is a candidate for
        deletion, if error_counter already reached configured threshold and project
        has no mapping. If mapping exists, but project doesn't have any versions it's
        still a candidate for deletion.

        Args:
            project: Project to check

        Returns:
            True if project is candidate for deletion, False otherwise.
        """
        if project.error_counter < config.get("CHECK_ERROR_THRESHOLD"):
            return False
        stmt = sa.select(models.Packages).filter(
            models.Packages.project_id == project.id
        )
        packages = db.session.scalars(stmt).all()
        if packages:
            return bool(not project.versions)

        return True

    def blacklist_project(self, project: models.Project, reset_time: arrow.Arrow):
        """
        Add specified project to `self.ratelimit_queue`, add backend to
        `self.blacklist_dict` and increment `self.ratelimit_counter`.

        Args:
            project: Project to blacklist
            reset_time: Time when the ratelimit will be reset
        """
        with self.blacklist_dict_lock:
            if project.backend not in self.blacklist_dict:
                _log.debug(
                    "Rate limit threshold reached. Adding %s to blacklist",
                    project.backend,
                )
                self.blacklist_dict[project.backend] = reset_time.to("utc").datetime
        with self.ratelimit_queue_lock:
            if project.backend not in self.ratelimit_queue:
                self.ratelimit_queue[project.backend] = []

            self.ratelimit_queue[project.backend].append(project.id)

        with self.ratelimit_counter_lock:
            self.ratelimit_counter += 1

    def run(self):
        """
        Start the check run, the run is made of three stages:
        1. Preparation - get current date, clear counters, prepare queue
            of project
        2. Execution - process every project in the queue
        3. Finalize - create `db.Run` entry with counters and time
        """
        with self.flask_app.app_context():
            # 1. Preparation phase
            # We must convert it to datetime for comparison with sqlalchemy TIMESTAMP column
            time = arrow.now("UTC").datetime
            self.clear_counters()
            queue = self.construct_queue(time)
            total_count = len(queue)
            projects_left = len(queue)
            projects_iter = iter(queue)

            if not queue:
                return

            # 2. Execution
            _log.info(
                "Starting check on %s for total of %s projects", time, total_count
            )

            futures = {}
            pool_size = config.get("CRON_POOL")
            timeout = config.get("CHECK_TIMEOUT")
            with ThreadPoolExecutor(pool_size) as pool:
                # Wait till every project in queue is checked
                while projects_left:
                    for project in projects_iter:
                        future = pool.submit(self.update_project, project)
                        futures[future] = project
                        if len(futures) > pool_size:
                            break  # limit job submissions

                    # Wait for jobs that aren't completed yet
                    try:
                        for future in as_completed(futures, timeout=timeout):
                            projects_left -= 1  # one project down

                            # log any exception
                            if future.exception():
                                try:
                                    future.result()
                                except Exception as e:
                                    _log.exception(
                                        "Exception while checking project: %s",
                                        e,
                                        exc_info=True,
                                    )

                            del futures[future]

                            break  # give a chance to add more jobs
                    except TimeoutError:
                        projects_left -= 1
                        _log.info(
                            "Thread was killed because the execution took too long."
                        )
                        with self.error_counter_lock:
                            self.error_counter += 1

            # 3. Finalize
            _log.info(
                "Check done. Checked (%s): error (%s), success (%s), limit (%s)",
                total_count,
                self.error_counter,
                self.success_counter,
                self.ratelimit_counter,
            )

            run = models.Run(
                created_on=time,
                total_count=total_count,
                error_count=self.error_counter,
                ratelimit_count=self.ratelimit_counter,
                success_count=self.success_counter,
            )
            db.session.add(run)
            db.session.commit()

    def clear_counters(self):
        """
        Clear all counters.
        """
        with self.error_counter_lock:
            self.error_counter = 0
        with self.ratelimit_counter_lock:
            self.ratelimit_counter = 0
        with self.success_counter_lock:
            self.success_counter = 0

    def construct_queue(self, time: datetime) -> list[int]:
        """
        Construct queue of projects for current run. This queue will be created from
        every project that is ready to check and those that were blacklisted because
        of ratelimit in previous run.

        Args:
            time: Start of the current run

        Returns:
            Queue of project's ids to check. Blacklisted projects will be on start of
            the queue
        """
        queue: list[int] = []
        # Add blacklisted items first
        backends = []
        for backend, reset_time in self.blacklist_dict.items():
            if reset_time < time:
                with self.ratelimit_queue_lock:
                    queue += self.ratelimit_queue[backend]
                    # Erase project list after adding it to queue
                    del self.ratelimit_queue[backend]

                backends.append(backend)

        # Erase backends that were processed from blacklist dictionary
        for backend in backends:
            del self.blacklist_dict[backend]

        if queue:
            archived_stmt = sa.select(models.Project).filter(
                models.Project.id.in_(queue),
                models.Project.archived.is_(True),
            )
            archived_ids = {
                project.id for project in db.session.scalars(archived_stmt).all()
            }
            queue = [pid for pid in queue if pid not in archived_ids]

        # Get all projects, that are ready for check
        stmt = (
            sa.select(models.Project)
            .filter(
                models.Project.next_check.__lt__(time),
                models.Project.archived.is_(False),
            )
            .order_by(models.Project.name)
        )
        projects = db.session.scalars(stmt).all()
        # Create list of projects that should be checked but belong to blacklisted backend
        blacklisted_projects = []
        for project in projects:
            if project.backend in self.blacklist_dict:
                blacklisted_projects.append(project)

        queue += [
            project.id for project in projects if project not in blacklisted_projects
        ]

        # Use ordered set to have the order of the elements, but still have uniqueness
        ord_set = OrderedSet(queue)

        return list(ord_set)


def handle_sigterm(signum, frame):
    """
    Signal handler for graceful shutdown on SIGTERM and SIGINT.

    Uses os._exit(0) to immediately terminate all worker threads rather than
    blocking on in-flight network requests during container shutdown.
    """
    _log.info("Received termination signal (%s), shutting down.", signum)
    os._exit(0)


def main():  # pragma: no cover
    """
    Main function.
    """
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)

    flask_app = app.create(config)
    with flask_app.app_context():
        db.manager.sync()
    checker = Checker()
    while True:
        checker.run()
        sleep(WAIT_TIME)


if __name__ == "__main__":
    # Main
    main()

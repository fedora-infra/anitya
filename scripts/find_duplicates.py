#!/usr/bin/env python
"""Find duplicate projects and print them to stdout."""

from collections import defaultdict
import logging

import sqlalchemy as sa
from sqlalchemy.orm import selectinload

from anitya import app
from anitya.db import db, models
from anitya.config import config
from anitya.lib import plugins

_log = logging.getLogger("anitya")
_log.setLevel(level=logging.INFO)


class Project:
    """
    Class to represent project in anitya locally.
    """

    id: int
    name: str
    latest_version: str
    homepage: str
    backend: str
    version_url: str
    regex: str
    package_names: list[str]
    duplicates: list[tuple]

    def __init__(self, id: int):
        """Constructor."""
        self.id = id
        self.name = ""
        self.latest_version = ""
        self.homepage = ""
        self.backend = ""
        self.version_url = ""
        self.regex = ""
        self.package_names = []
        self.duplicates = []

    def compare(self, other):
        """Compare two projects and save the result."""
        match_cnt = 0
        max_match = 7
        for key in ["name", "latest_version", "homepage", "version_url", "regex"]:
            # Skip empty values
            if not getattr(self, key) or not getattr(other, key):
                max_match = max_match - 1
                continue
            if getattr(self, key) == getattr(other, key):
                match_cnt = match_cnt + 1

        if match_cnt > 0 and self.backend == other.backend:
            match_cnt = match_cnt + 1

        for package_name in self.package_names:
            if package_name in other.package_names:
                match_cnt = match_cnt + 1
                break

        if match_cnt > 0:
            percentage = round(match_cnt / max_match * 100)
            self.duplicates.append((percentage, other.id))


def load_projects():
    """Load projects and convert them to local objects."""
    flask_app = app.create(config)

    projects_obj = []

    with flask_app.app_context():
        db.manager.sync()
        stmt = (
            sa.select(models.Project)
            .options(selectinload(models.Project.packages))
            .order_by(models.Project.id)
        )

        projects = db.session.scalars(stmt).all()
        _log.info("Found %d projects", len(projects))

        for project in projects:
            project_obj = Project(project.id)
            backend = plugins.get_plugin(project.backend)

            project_obj.name = project.name.lower()
            project_obj.latest_version = project.latest_version
            project_obj.homepage = project.homepage.lower() if project.homepage else ""
            project_obj.backend = project.backend
            project_obj.version_url = backend.get_version_url(project)
            project_obj.regex = project.regex.lower() if project.regex else ""
            project_obj.package_names = [
                package.package_name for package in project.packages
            ]

            projects_obj.append(project_obj)

        # Release ORM objects from the session.
        db.session.expunge_all()

    return projects_obj


def main():
    projects = load_projects()

    for i in range(len(projects)):
        project = projects[i]
        _log.info("Comparing project %d[%s]", project.id, project.name)
        for j in range(i, len(projects)):
            if projects[i].id == projects[j].id:
                continue
            other_project = projects[j]
            project.compare(other_project)

    results = defaultdict(list)

    for project in projects:
        for duplicate in project.duplicates:
            results[duplicate[0]].append(
                f"https://release-monitoring.org/project/{project.id} "
                f"https://release-monitoring.org/project/{duplicate[1]}"
            )

    sorted_results = dict(sorted(results.items(), reverse=True))

    for percentage, lines in sorted_results.items():
        for line in lines:
            print(f"{percentage}% " + line)


if __name__ == "__main__":
    # Main
    main()

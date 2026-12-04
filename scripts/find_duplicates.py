#!/usr/bin/env python
"""Find duplicate projects and print them to stdout."""

from collections import defaultdict
from pprint import pprint
import logging

import sqlalchemy as sa

from anitya import app
from anitya.db import db, models
from anitya.config import config
from anitya.lib import plugins

_log = logging.getLogger("anitya")


def main():  # pragma: no cover
    """
    Main function.
    """
    flask_app = app.create(config)
    with flask_app.app_context():
        db.manager.sync()

        # Get all projects
        stmt = sa.select(models.Project).order_by(models.Project.name)
        projects = db.session.scalars(stmt).all()
        _log.info("Retrieved %d projects from database", len(projects))

    projects_dict = {}

    # Get only the params we care about
    for project in projects:
        backend = plugins.get_plugin(project.backend)
        version_url = backend.get_version_url(project)
        projects_dict[project.id] = {
            "homepage": project.homepage,
            "version_url": version_url,
            "name": project.name,
        }

    # Find the duplicates based on the key values
    for key in ("version_url", "homepage", "name"):
        values = defaultdict(list)

        for project_id, project in projects_dict.items():
            values[project[key]].append(project_id)

        duplicates = {
            value: project_ids
            for value, project_ids in values.items()
            if len(project_ids) > 1
        }

        print(f"{key}")
        print("==========")
        pprint(duplicates)


if __name__ == "__main__":
    # Main
    main()

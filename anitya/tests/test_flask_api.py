# -*- coding: utf-8 -*-
#
# Copyright © 2014-2020  Red Hat, Inc.
#
# This copyrighted material is made available to anyone wishing to use,
# modify, copy, or redistribute it subject to the terms and conditions
# of the GNU General Public License v.2, or (at your option) any later
# version.  This program is distributed in the hope that it will be
# useful, but WITHOUT ANY WARRANTY expressed or implied, including the
# implied warranties of MERCHANTABILITY or FITNESS FOR A PARTICULAR
# PURPOSE.  See the GNU General Public License for more details.  You
# should have received a copy of the GNU General Public License along
# with this program; if not, write to the Free Software Foundation,
# Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301, USA.
#
# Any Red Hat trademarks that are incorporated in the source
# code or documentation are not subject to the GNU General Public
# License and may only be used or replicated with the express permission
# of Red Hat, Inc.
#

"""
anitya tests for the flask API.
"""

import json
import unittest
from unittest import mock

import anitya_schema
from fedora_messaging import testing as fml_testing

from anitya.db import models
from anitya.lib.backends import REGEX
from anitya.tests.base import (
    DatabaseTestCase,
    create_distro,
    create_ecosystem_projects,
    create_package,
    create_project,
)


# Py3 compatibility: UTF-8 decoding and JSON decoding may be separate steps
def _read_json(output):
    return json.loads(output.get_data(as_text=True))


class AnityaWebAPItests(DatabaseTestCase):
    """Flask API tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        self.flask_app.config["TESTING"] = True
        self.app = self.flask_app.test_client()

    def test_api_docs_no_slash(self):
        """Assert the legacy /api endpoint redirects to docs."""
        output = self.app.get("/api")
        self.assertEqual(302, output.status_code)
        self.assertEqual("/static/docs/api.html", output.headers["Location"])

    def test_api_docs_with_slash(self):
        """Assert the legacy /api/ endpoint redirects to docs."""
        output = self.app.get("/api/")
        self.assertEqual(302, output.status_code)
        self.assertEqual("/static/docs/api.html", output.headers["Location"])

    def test_api_projects(self):
        """Test the api_projects function of the API."""
        create_distro(self.session)

        output = self.app.get("/api/projects")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)

        exp = {"projects": [], "total": 0}
        self.assertEqual(data, exp)

        create_project(self.session)

        output = self.app.get("/api/projects/")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)

        for key in range(len(data["projects"])):
            del data["projects"][key]["created_on"]
            del data["projects"][key]["updated_on"]

        exp = {
            "projects": [
                {
                    "id": 1,
                    "backend": "custom",
                    "homepage": "https://www.geany.org/",
                    "ecosystem": "https://www.geany.org/",
                    "name": "geany",
                    "regex": "DEFAULT",
                    "version": None,
                    "version_url": "https://www.geany.org/Download/Releases",
                    "versions": [],
                    "stable_versions": [],
                },
                {
                    "id": 3,
                    "backend": "custom",
                    "homepage": "https://fedorahosted.org/r2spec/",
                    "ecosystem": "https://fedorahosted.org/r2spec/",
                    "name": "R2spec",
                    "regex": None,
                    "version": None,
                    "version_url": None,
                    "versions": [],
                    "stable_versions": [],
                },
                {
                    "id": 2,
                    "backend": "custom",
                    "homepage": "https://subsurface-divelog.org/",
                    "ecosystem": "https://subsurface-divelog.org/",
                    "name": "subsurface",
                    "regex": "DEFAULT",
                    "version": None,
                    "version_url": "https://subsurface-divelog.org/downloads/",
                    "versions": [],
                    "stable_versions": [],
                },
            ],
            "total": 3,
        }

        self.assertEqual(data, exp)

        output = self.app.get("/api/projects/?pattern=ge")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)

        for key in range(len(data["projects"])):
            del data["projects"][key]["created_on"]
            del data["projects"][key]["updated_on"]

        exp = {
            "projects": [
                {
                    "id": 1,
                    "backend": "custom",
                    "homepage": "https://www.geany.org/",
                    "ecosystem": "https://www.geany.org/",
                    "name": "geany",
                    "regex": "DEFAULT",
                    "version": None,
                    "version_url": "https://www.geany.org/Download/Releases",
                    "versions": [],
                    "stable_versions": [],
                }
            ],
            "total": 1,
        }

        self.assertEqual(data, exp)

        output = self.app.get("/api/projects/?homepage=https://www.geany.org/")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)

        for key in range(len(data["projects"])):
            del data["projects"][key]["created_on"]
            del data["projects"][key]["updated_on"]

        exp = {
            "projects": [
                {
                    "id": 1,
                    "backend": "custom",
                    "homepage": "https://www.geany.org/",
                    "ecosystem": "https://www.geany.org/",
                    "name": "geany",
                    "regex": "DEFAULT",
                    "version": None,
                    "version_url": "https://www.geany.org/Download/Releases",
                    "versions": [],
                    "stable_versions": [],
                }
            ],
            "total": 1,
        }

        self.assertEqual(data, exp)

        output = self.app.get("/api/projects/?pattern=foo&homepage=bar")
        self.assertEqual(output.status_code, 400)

    def test_api_packages_wiki_list(self):
        """Test the api_packages_wiki_list function of the API."""
        create_distro(self.session)
        output = self.app.get("/api/packages/wiki/")
        self.assertEqual(output.status_code, 200)

        self.assertEqual(output.data, b"")

        create_project(self.session)
        create_package(self.session)

        output = self.app.get("/api/packages/wiki/")
        self.assertEqual(output.status_code, 200)

        exp = (
            b"* geany DEFAULT https://www.geany.org/Download/Releases\n"
            b"* subsurface DEFAULT https://subsurface-divelog.org/downloads/"
        )
        self.assertEqual(output.data, exp)

    def test_api_projects_names(self):
        """Test the api_projects_names function of the API."""
        create_distro(self.session)
        output = self.app.get("/api/projects/names")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)

        exp = {"projects": [], "total": 0}
        self.assertEqual(data, exp)

        create_project(self.session)
        create_package(self.session)

        output = self.app.get("/api/projects/names/")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)

        exp = {"projects": ["geany", "R2spec", "subsurface"], "total": 3}
        self.assertEqual(data, exp)

        output = self.app.get("/api/projects/names/?pattern=ge")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)

        exp = {"projects": ["geany"], "total": 1}
        self.assertEqual(data, exp)

        output = self.app.get("/api/projects/names/?limit=2")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)
        self.assertEqual(len(data["projects"]), 2)
        self.assertEqual(data["total"], 2)

        output = self.app.get("/api/projects/names/?limit=-1")
        self.assertEqual(output.status_code, 400)

    def test_api_projects_names_deduplication(self):
        """Assert that projects sharing the same name are deduplicated in autocomplete."""
        p1 = models.Project(
            name="polyglot",
            homepage="https://pypi.org/project/polyglot/",
            backend="PyPI",
            ecosystem_name="pypi",
        )
        p2 = models.Project(
            name="polyglot",
            homepage="https://rubygems.org/gems/polyglot",
            backend="Rubygems",
            ecosystem_name="rubygems",
        )
        self.session.add_all([p1, p2])
        self.session.commit()

        output = self.app.get("/api/projects/names/?pattern=polyg")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)
        self.assertEqual(data["projects"], ["polyglot"])
        self.assertEqual(data["total"], 1)

    def test_api_projects_names_escapes_wildcards(self):
        """Assert literal '_', '%', and '\\' in pattern do not act as SQL wildcards."""
        projects = [
            models.Project(
                name="foo_bar",
                homepage="https://example.com/foo_bar",
                backend="custom",
            ),
            models.Project(
                name="fooxbar",
                homepage="https://example.com/fooxbar",
                backend="custom",
            ),
            models.Project(
                name="100%pure",
                homepage="https://example.com/100pure",
                backend="custom",
            ),
            models.Project(
                name="1000pure",
                homepage="https://example.com/1000pure",
                backend="custom",
            ),
            models.Project(
                name="a\\b_c",
                homepage="https://example.com/abc",
                backend="custom",
            ),
            models.Project(
                name="axbxc",
                homepage="https://example.com/axbxc",
                backend="custom",
            ),
        ]
        self.session.add_all(projects)
        self.session.commit()

        for pattern, expected in [
            ("foo_bar", ["foo_bar"]),
            ("foo_b", ["foo_bar"]),
            ("100%25", ["100%pure"]),
            ("a\\b_", ["a\\b_c"]),
        ]:
            output = self.app.get(f"/api/projects/names/?pattern={pattern}")
            self.assertEqual(output.status_code, 200)
            data = _read_json(output)
            self.assertEqual(data["projects"], expected)
            self.assertEqual(data["total"], len(expected))

    def test_api_projects_versions(self):
        """
        Assert that the correct version prefix is removed.
        Test for https://github.com/fedora-infra/anitya/issues/1026
        """
        project = models.Project(
            name="test",
            homepage="https://example.com",
            backend="custom",
            version_scheme="RPM",
            version_prefix="test-",
            latest_version="0.1.0",
        )
        self.session.add(project)
        self.session.commit()

        version = models.ProjectVersion(
            project_id=project.id, version="test-0.1.0", project=project
        )
        self.session.add(version)
        self.session.commit()

        output = self.app.get("/api/projects/?homepage=https://example.com")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)

        for key in range(len(data["projects"])):
            del data["projects"][key]["created_on"]
            del data["projects"][key]["updated_on"]

        exp = {
            "projects": [
                {
                    "id": 1,
                    "backend": "custom",
                    "homepage": "https://example.com",
                    "ecosystem": "https://example.com",
                    "name": "test",
                    "regex": None,
                    "version": "0.1.0",
                    "version_url": None,
                    "versions": ["0.1.0"],
                    "stable_versions": ["0.1.0"],
                }
            ],
            "total": 1,
        }
        self.assertEqual(data, exp)

    def test_api_get_version(self):
        """Test the api_get_version function of the API."""
        create_distro(self.session)

        with fml_testing.mock_sends():
            output = self.app.post("/api/version/get")
        self.assertEqual(output.status_code, 400)
        data = _read_json(output)

        exp = {"error": ["No project id specified"], "output": "notok"}
        self.assertEqual(data, exp)

        with fml_testing.mock_sends():
            output = self.app.post("/api/version/get", data={"id": "abc"})
        self.assertEqual(output.status_code, 400)
        data = _read_json(output)
        self.assertEqual(
            data, {"error": ["Project id must be an integer"], "output": "notok"}
        )

        create_project(self.session)
        create_package(self.session)

        data = {"id": 10}
        with fml_testing.mock_sends():
            output = self.app.post("/api/version/get", data=data)
        self.assertEqual(output.status_code, 404)
        data = _read_json(output)

        exp = {"error": "No such project", "output": "notok"}
        self.assertEqual(data, exp)

        # Modify the project so that it fails
        project = models.Project.get(self.session, 1)
        project.version_url = "https://www.geany.org/Down"
        self.session.add(project)
        self.session.commit()

        data = {"id": 1}
        with fml_testing.mock_sends():
            output = self.app.post("/api/version/get", data=data)
        self.assertEqual(output.status_code, 400)
        data = _read_json(output)

        exp = {
            "error": [
                "geany: no upstream version found. "
                "- https://www.geany.org/Down -"
                " " + REGEX % ({"name": "geany"})
            ],
            "output": "notok",
        }

        self.assertEqual(data, exp)

        # Modify it back:
        project.version_url = "https://www.geany.org/Download/Releases"
        self.session.add(project)
        self.session.commit()

        data = {"id": 1}
        with fml_testing.mock_sends(
            anitya_schema.ProjectVersionUpdated, anitya_schema.ProjectVersionUpdatedV2
        ):
            output = self.app.post("/api/version/get", data=data)
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)

        exp = {
            "versions": [],
        }

        self.assertEqual(data, exp)

    def test_api_get_version_exists(self):
        """Test the api_get_version when returning a version."""
        create_distro(self.session)
        create_project(self.session)

        data = {"id": 1, "test": True}
        output = self.app.post("/api/version/get", data=data)

        self.assertEqual(output.status_code, 200)
        data = _read_json(output)

        exp = {"versions": ["1.36"]}

        self.assertEqual(data, exp)

    @mock.patch("anitya.lib.utilities.check_project_release", return_value=["1.36"])
    def test_api_get_version_test_param_boolean(self, mock_check):
        """Test that the 'test' form parameter is parsed as a boolean."""
        create_distro(self.session)
        create_project(self.session)

        for value, expected in [
            (None, False),
            ("false", False),
            ("False", False),
            ("0", False),
            ("no", False),
            ("off", False),
            ("", False),
            ("true", True),
            ("True", True),
            ("1", True),
            ("yes", True),
            ("on", True),
        ]:
            with self.subTest(value=value):
                mock_check.reset_mock()
                data = {"id": 1} if value is None else {"id": 1, "test": value}
                output = self.app.post("/api/version/get", data=data)
                self.assertEqual(output.status_code, 200)
                mock_check.assert_called_once()
                self.assertIs(mock_check.call_args.kwargs["test"], expected)

    def test_api_get_project(self):
        """Test the api_get_project function of the API."""
        create_distro(self.session)
        output = self.app.get("/api/project/")
        self.assertEqual(output.status_code, 404)

        output = self.app.get("/api/project/10")
        self.assertEqual(output.status_code, 404)
        data = _read_json(output)

        exp = {"error": "no such project", "output": "notok"}
        self.assertEqual(data, exp)

        create_project(self.session)
        create_package(self.session)

        output = self.app.get("/api/project/10")
        self.assertEqual(output.status_code, 404)

        output = self.app.get("/api/project/1")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)

        del data["created_on"]
        del data["updated_on"]

        exp = {
            "id": 1,
            "backend": "custom",
            "homepage": "https://www.geany.org/",
            "ecosystem": "https://www.geany.org/",
            "name": "geany",
            "regex": "DEFAULT",
            "version": None,
            "version_url": "https://www.geany.org/Download/Releases",
            "versions": [],
            "stable_versions": [],
            "packages": [{"distro": "Fedora", "package_name": "geany"}],
        }

        self.assertEqual(exp, data)

    def test_api_get_project_distro(self):
        """Test the api_get_project_distro function of the API."""
        create_distro(self.session)
        output = self.app.get("/api/project/Fedora/geany")
        self.assertEqual(output.status_code, 404)
        data = _read_json(output)

        exp = {
            "error": 'No package "geany" found in distro "Fedora"',
            "output": "notok",
        }
        self.assertEqual(data, exp)

        create_project(self.session)
        create_package(self.session)

        output = self.app.get("/api/project/Fedora/gnome-terminal/")
        self.assertEqual(output.status_code, 404)
        data = _read_json(output)

        exp = {
            "error": 'No package "gnome-terminal" found in distro ' '"Fedora"',
            "output": "notok",
        }
        self.assertEqual(data, exp)

        output = self.app.get("/api/project/Fedora/geany/")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)

        del data["created_on"]
        del data["updated_on"]

        exp = {
            "id": 1,
            "backend": "custom",
            "homepage": "https://www.geany.org/",
            "ecosystem": "https://www.geany.org/",
            "name": "geany",
            "regex": "DEFAULT",
            "version": None,
            "version_url": "https://www.geany.org/Download/Releases",
            "versions": [],
            "stable_versions": [],
            "packages": [{"distro": "Fedora", "package_name": "geany"}],
        }

        self.assertEqual(data, exp)

    def test_api_get_project_by_ecosystem(self):
        """Test the api_get_project_ecosystem function of the API."""
        create_distro(self.session)
        output = self.app.get("/api/by_ecosystem/pypi/pypi_and_npm")
        self.assertEqual(output.status_code, 404)
        data = _read_json(output)

        exp = {
            "error": 'No project "pypi_and_npm" found in ecosystem "pypi"',
            "output": "notok",
        }
        self.assertEqual(data, exp)

        create_ecosystem_projects(self.session)

        output = self.app.get("/api/by_ecosystem/pypi/not-a-project")
        self.assertEqual(output.status_code, 404)
        data = _read_json(output)

        exp = {
            "error": 'No project "not-a-project" found in ecosystem "pypi"',
            "output": "notok",
        }
        self.assertEqual(data, exp)

        output = self.app.get("/api/by_ecosystem/pypi/pypi_and_npm")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)

        del data["created_on"]
        del data["updated_on"]

        exp = {
            "id": 1,
            "backend": "PyPI",
            "homepage": "https://example.com/not-a-real-pypi-project",
            "ecosystem": "pypi",
            "name": "pypi_and_npm",
            "regex": None,
            "version": None,
            "version_url": None,
            "versions": [],
            "stable_versions": [],
            "packages": [],
        }
        self.assertEqual(data, exp)

        output = self.app.get("/api/by_ecosystem/pypi/uppercase_name")
        self.assertEqual(output.status_code, 200)

    def test_api_distro_names(self):
        """Test the api_distro_names function of the API."""
        create_distro(self.session)
        output = self.app.get("/api/distro/names")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)
        exp = {"distro": ["Debian", "Fedora"], "total": 2}

        self.assertEqual(exp, data)

        output = self.app.get("/api/distro/names?pattern=F")
        self.assertEqual(output.status_code, 200)
        data = _read_json(output)

        exp = {
            "distro": [
                "Fedora",
            ],
            "total": 1,
        }

        self.assertEqual(exp, data)


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(AnityaWebAPItests)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

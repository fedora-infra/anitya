# -*- coding: utf-8 -*-
#
# Copyright © 2018  Elliott Sales de Andrade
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

"""
anitya tests for the CRAN backend.
"""

from unittest import mock

import anitya.lib.backends.cran as backend
from anitya.db import models
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "CRAN (R)"


class CranBackendTests(DatabaseTestCase):
    """CRAN backend tests."""

    def setUp(self):
        """Set up the environment, ran before every tests."""
        super().setUp()

        create_distro(self.session)

    def test_get_version_missing_project(self):
        """Assert an AnityaPluginException is raised for projects that result in 404."""
        project = models.Project(
            name="non-existent-name-that-cannot-exist",
            homepage="https://cran.r-project.org/web/packages/non-existent-name-that-cannot-exist/",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        self.assertRaises(
            AnityaPluginException, backend.CranBackend.get_version, project
        )

    def test_get_version(self):
        """Test the get_version function of the CRAN backend."""
        project = models.Project(
            name="whisker",
            homepage="https://github.com/edwindj/whisker",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        obs = backend.CranBackend.get_version(project)
        self.assertEqual(obs, "0.3-2")

    def test_get_version_url(self):
        """Assert that correct url is returned."""
        project = models.Project(
            name="test", homepage="http://example.org", backend=BACKEND
        )
        exp = "https://crandb.r-pkg.org/test/all"

        obs = backend.CranBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_not_modified(self):
        """Assert that not modified response is handled correctly"""
        project = models.Project(
            name="whisker",
            homepage="https://github.com/edwindj/whisker",
            backend=BACKEND,
        )
        exp_url = "https://crandb.r-pkg.org/whisker"

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(status_code=304)
            versions = backend.CranBackend.get_version(project)

            m_call.assert_called_with(exp_url, last_change=None)
            self.assertEqual(versions, None)

    def test_get_versions_missing_project(self):
        """Assert an AnityaPluginException is raised for projects that result in 404."""
        project = models.Project(
            name="non-existent-name-that-cannot-exist",
            homepage="https://cran.r-project.org/web/packages/non-existent-name-that-cannot-exist/",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        self.assertRaises(
            AnityaPluginException, backend.CranBackend.get_versions, project
        )

    def test_get_versions(self):
        """Test the get_versions function of the CRAN backend."""
        project = models.Project(
            name="whisker",
            homepage="https://github.com/edwindj/whisker",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        obs = backend.CranBackend.get_ordered_versions(project)
        self.assertEqual(obs, ["0.1", "0.3-2"])

    def test_get_versions_not_modified(self):
        """Assert that not modified response is handled correctly"""
        project = models.Project(
            name="whisker",
            homepage="https://github.com/edwindj/whisker",
            backend=BACKEND,
        )
        exp_url = "https://crandb.r-pkg.org/whisker/all"

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(status_code=304)
            versions = backend.CranBackend.get_versions(project)

            m_call.assert_called_with(exp_url, last_change=None)
            self.assertEqual(versions, [])

    def test_is_url_valid(self):
        """Test the is_url_valid function of the CRAN backend."""
        self.assertTrue(
            backend.CranBackend.is_url_valid(
                "https://cran.r-project.org/web/packages/tidyverse/"
            )
        )
        self.assertTrue(
            backend.CranBackend.is_url_valid(
                "http://cran.r-project.org/web/packages/tidyverse/"
            )
        )
        self.assertTrue(
            backend.CranBackend.is_url_valid(
                "HTTPS://cran.r-project.org/web/packages/tidyverse/"
            )
        )
        self.assertTrue(
            backend.CranBackend.is_url_valid(
                "https://cran.r-project.org/package=tidyverse"
            )
        )
        self.assertTrue(
            backend.CranBackend.is_url_valid(
                "cran.r-project.org/web/packages/tidyverse/"
            )
        )
        self.assertFalse(backend.CranBackend.is_url_valid("https://example.com"))
        self.assertFalse(
            backend.CranBackend.is_url_valid(
                "https://evil-cran.r-project.org/web/packages/tidyverse/"
            )
        )
        self.assertFalse(
            backend.CranBackend.is_url_valid(
                "https://cran.r-project.org.attacker.com/foo"
            )
        )

    def test_parse_url(self):
        """Test the parse_url function of the CRAN backend."""
        cases = [
            (
                "https://cran.r-project.org/web/packages/tidyverse/",
                "tidyverse",
            ),
            ("https://cran.r-project.org/web/packages/tidyverse", "tidyverse"),
            ("cran.r-project.org/web/packages/tidyverse/", "tidyverse"),
            ("https://cran.r-project.org/package=tidyverse", "tidyverse"),
            (
                "https://cran.r-project.org/web/packages/tidyverse/index.html",
                "tidyverse",
            ),
            (
                "https://cran.r-project.org/web/packages/devtools/?utm_source=cran",
                "devtools",
            ),
            (
                "https://cran.r-project.org/web/packages/devtools/#readme",
                "devtools",
            ),
            ("https://cran.r-project.org/other/devtools", "devtools"),
        ]
        for url, exp_name in cases:
            with self.subTest(url=url):
                output = backend.CranBackend.parse_url(url)
                exp = {
                    "name": exp_name,
                    "homepage": (
                        f"https://cran.r-project.org/web/packages/{exp_name}/"
                    ),
                    "backend": "CRAN (R)",
                    "version_url": (
                        f"https://cran.r-project.org/web/packages/{exp_name}/"
                    ),
                    "version_scheme": "RPM",
                }
                self.assertEqual(output, exp)

    def test_parse_url_directory_prefill(self):
        """Test that partial or directory CRAN URLs pre-fill safely without crashing."""
        directory_cases = [
            ("https://cran.r-project.org", ""),
            ("https://cran.r-project.org/", ""),
            ("https://cran.r-project.org/web/packages", ""),
            ("https://cran.r-project.org/web/packages/", ""),
            ("https://cran.r-project.org/package=", ""),
        ]
        for url, exp_name in directory_cases:
            with self.subTest(url=url):
                res = backend.CranBackend.parse_url(url)
                self.assertEqual(res["name"], exp_name)
                self.assertEqual(res["homepage"], "https://cran.r-project.org/")
                self.assertEqual(res["backend"], "CRAN (R)")
                self.assertEqual(res["version_url"], "https://cran.r-project.org/")
                self.assertEqual(res["version_scheme"], "RPM")

    def test_check_feed(self):
        """Test the check_feed method of the CRAN backend."""
        generator = backend.CranBackend.check_feed()
        items = list(generator)

        self.assertEqual(
            items[0],
            (
                "xtractomatic",
                "https://github.com/rmendels/xtractomatic",
                "CRAN (R)",
                "3.4.2",
            ),
        )
        self.assertEqual(
            items[1],
            ("FedData", "https://github.com/ropensci/FedData", "CRAN (R)", "2.5.2"),
        )
        # etc...

    @mock.patch("anitya.lib.backends.cran.CranBackend.call_url")
    def test_check_feed_non_list_response(self, mock_call):
        """Test check_feed handles non-list JSON responses gracefully without crashing."""
        mock_resp = mock.Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "error": "not_found",
            "reason": "Database does not exist.",
        }
        mock_call.return_value = mock_resp

        items = list(backend.CranBackend.check_feed())
        self.assertEqual(items, [])

    @mock.patch("anitya.lib.backends.cran.CranBackend.call_url")
    def test_check_feed_malformed_items(self, mock_call):
        """Test check_feed skips malformed or missing items gracefully."""
        mock_resp = mock.Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [
            "not_a_dict",
            {"name": "pkg1"},
            {"package": {"Version": "1.0.0"}},
            {"name": "pkg2", "package": "not_a_dict"},
            {"name": "pkg3", "package": {"Version": ""}},
            {
                "name": "pkg4",
                "package": {
                    "Version": "1.2.0",
                    "URL": "https://example.com/pkg4",
                },
            },
        ]
        mock_call.return_value = mock_resp

        items = list(backend.CranBackend.check_feed())
        self.assertEqual(len(items), 1)
        self.assertEqual(
            items[0],
            ("pkg4", "https://example.com/pkg4", "CRAN (R)", "1.2.0"),
        )

    @mock.patch("anitya.lib.backends.cran.CranBackend.call_url")
    def test_check_feed_null_url(self, mock_call):
        """Test check_feed falls back to canonical URL when package URL is None."""
        mock_resp = mock.Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [
            {
                "name": "pkg_null_url",
                "package": {"Version": "3.1.0", "URL": None},
            }
        ]
        mock_call.return_value = mock_resp

        items = list(backend.CranBackend.check_feed())
        self.assertEqual(len(items), 1)
        self.assertEqual(
            items[0],
            (
                "pkg_null_url",
                "https://cran.r-project.org/web/packages/pkg_null_url",
                "CRAN (R)",
                "3.1.0",
            ),
        )

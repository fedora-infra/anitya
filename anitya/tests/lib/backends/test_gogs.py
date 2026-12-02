# -*- coding: utf-8 -*-
#
# Copyright © 2022 Erol Keskin <erolkeskin.dev@gmail.com>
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
Anitya tests for the Gogs backend.
"""

import unittest

import anitya.lib.backends.gogs as backend
from anitya.db import models
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "Gogs"


class GogsBackendtests(DatabaseTestCase):
    """Gogs backend tests."""

    def setUp(self):
        """Set up the environment, ran before every tests."""
        super().setUp()

        create_distro(self.session)
        self.create_project()

    def create_project(self):
        """Create some basic projects to work with."""
        self.projects = {}

        project = models.Project(
            name="libreboot",
            homepage="https://notabug.org/libreboot/lbmk",
            backend=BACKEND,
        )
        self.session.add(project)
        self.projects["valid_with_homepage"] = project

        project = models.Project(
            name="lbwww",
            homepage="https://libreboot.org",
            version_url="https://notabug.org/libreboot/lbwww",
            backend=BACKEND,
        )
        self.session.add(project)
        self.projects["valid_with_version_url"] = project

        project = models.Project(
            name="osboot",
            homepage="https://notabug.org/osboot/osbmk",
            backend=BACKEND,
        )
        self.session.add(project)
        self.projects["valid_without_release"] = project

        project = models.Project(
            name="invalid url",
            backend=BACKEND,
            homepage="https://gogs.io/project_with_malformed_url",
        )
        self.session.add(project)
        self.projects["invalid_homepage"] = project

        self.session.commit()

    def test_get_version(self):
        """Test the get_version function of the Gogs backend."""

        project = self.projects["valid_with_homepage"]
        exp = "20220710"
        obs = backend.GogsBackend.get_version(project)
        self.assertEqual(obs, exp)

        project = self.projects["valid_with_version_url"]
        exp = "20220710"
        obs = backend.GogsBackend.get_version(project)
        self.assertEqual(obs, exp)

        project = self.projects["valid_without_release"]
        self.assertRaises(
            AnityaPluginException, backend.GogsBackend.get_version, project
        )

        project = self.projects["invalid_homepage"]
        self.assertRaises(
            AnityaPluginException, backend.GogsBackend.get_version, project
        )

    def test_get_version_url_project_homepage_only(self):
        """
        Assert that correct url is returned
        when only homepage is specified
        """

        project = self.projects["valid_with_homepage"]
        exp = "https://notabug.org/libreboot/lbmk/releases"
        obs = backend.GogsBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_project_slash_homepage(self):
        """
        Assert that correct url is returned
        when homepage is ending with slash
        """

        project = models.Project(homepage="https://gogs.io/group/project/")
        exp = "https://gogs.io/group/project/releases"
        obs = backend.GogsBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_project_version_url_only(self):
        """
        Assert that correct url is returned
        when only version_url is specified
        """

        project = self.projects["valid_with_version_url"]
        exp = "https://notabug.org/libreboot/lbwww/releases"
        obs = backend.GogsBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_project_slash_version_url(self):
        """
        Assert that correct url is returned
        when version_url is ending with slash
        """
        project = models.Project(version_url="https://gogs.io/group/project/")
        exp = "https://gogs.io/group/project/releases"
        obs = backend.GogsBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_project_invalid_homepage(self):
        """
        Assert that empty url is returned
        when project has invalid url
        """

        project = self.projects["invalid_homepage"]
        obs = backend.GogsBackend.get_version_url(project)

        self.assertEqual(obs, "")

    def test_get_versions_project_homepage_only(self):
        """
        Assert that correct versions are returned
        when only homepage is specified
        """

        project = self.projects["valid_with_homepage"]
        exp = ["20210522", "20211122", "20220710"]
        obs = backend.GogsBackend.get_ordered_versions(project)

        self.assertEqual(obs, exp)

    def test_get_versions_project_version_url_only(self):
        """
        Assert that correct versions are returned
        when only version_url is specified
        """

        project = self.projects["valid_with_version_url"]
        exp = ["20211122", "20220710"]
        obs = backend.GogsBackend.get_ordered_versions(project)

        self.assertEqual(obs, exp)

    def test_get_versions_project_invalid_homepage(self):
        """
        Assert that exception is thrown
        when invalid homepage is specified
        """

        project = self.projects["invalid_homepage"]
        self.assertRaises(
            AnityaPluginException, backend.GogsBackend.get_versions, project
        )

    def test_get_versions_project_without_any_release(self):
        """
        Assert that exception is thrown
        when no release found for project
        """

        project = self.projects["valid_without_release"]
        self.assertRaises(
            AnityaPluginException, backend.GogsBackend.get_versions, project
        )

    def test_get_version_url_sanitization(self):
        """Test that get_version_url sanitizes subpaths, .git, queries, and schemeless URLs."""
        cases = [
            (
                "https://notabug.org/owner/repo/releases",
                "https://notabug.org/owner/repo/releases",
            ),
            (
                "https://notabug.org/owner/repo.git",
                "https://notabug.org/owner/repo/releases",
            ),
            (
                "https://notabug.org/owner/repo.git/src/master",
                "https://notabug.org/owner/repo/releases",
            ),
            (
                "https://notabug.org/owner/repo?tab=1#top",
                "https://notabug.org/owner/repo/releases",
            ),
            (
                "notabug.org/owner/repo",
                "https://notabug.org/owner/repo/releases",
            ),
            (
                "http://notabug.org/owner/repo",
                "http://notabug.org/owner/repo/releases",
            ),
            (
                "https://notabug.org/owner/.git",
                "",
            ),
            (
                "ftp://notabug.org/owner/repo",
                "",
            ),
            (
                "",
                "",
            ),
        ]
        for url, exp in cases:
            project = models.Project(
                name="repo",
                homepage="http://example.org",
                version_url=url,
                backend=BACKEND,
            )
            self.assertEqual(backend.GogsBackend.get_version_url(project), exp)

    def test_is_url_valid(self):
        """Test the is_url_valid function of the Gogs backend."""
        valid_urls = [
            "https://notabug.org/libreboot/lbmk/",
            "http://notabug.org/libreboot/lbmk/",
            "https://notabug.org/libreboot/lbmk",
            "https://www.notabug.org/libreboot/lbmk",
            "notabug.org/libreboot/lbmk",
        ]
        for url in valid_urls:
            self.assertTrue(backend.GogsBackend.is_url_valid(url))

        invalid_urls = [
            "https://example.com",
            "https://evil-notabug.org/owner/repo",
            "https://notabug.org.attacker.com/owner/repo",
            "https://example.com/?q=notabug.org",
            "ftp://notabug.org/owner/repo",
            "",
        ]
        for url in invalid_urls:
            self.assertFalse(backend.GogsBackend.is_url_valid(url))

    def test_parse_url(self):
        """Test the parse_url function of the Gogs backend."""
        expected = {
            "name": "lbmk",
            "homepage": "https://notabug.org/libreboot/lbmk",
            "backend": "Gogs",
            "version_url": "https://notabug.org/libreboot/lbmk",
            "version_scheme": "RPM",
        }

        urls = [
            "https://notabug.org/libreboot/lbmk",
            "https://notabug.org/libreboot/lbmk/",
            "http://notabug.org/libreboot/lbmk",
            "notabug.org/libreboot/lbmk",
            "https://notabug.org/libreboot/lbmk.git",
            "https://notabug.org/libreboot/lbmk.git/releases",
            "https://notabug.org/libreboot/lbmk/releases",
            "https://notabug.org/libreboot/lbmk/src/master",
            "https://notabug.org/libreboot/lbmk/commits/master",
            "https://notabug.org/libreboot/lbmk/issues?q=open#top",
        ]
        for url in urls:
            self.assertEqual(backend.GogsBackend.parse_url(url), expected)

        # Repository names starting with subpath keywords should not be truncated
        for repo_name in ("src-tools", "wiki-docs", "releases-bot", "issues-tracker"):
            res = backend.GogsBackend.parse_url(
                f"https://notabug.org/owner/{repo_name}/releases"
            )
            self.assertEqual(res["name"], repo_name)
            self.assertEqual(res["homepage"], f"https://notabug.org/owner/{repo_name}")
            self.assertEqual(
                res["version_url"], f"https://notabug.org/owner/{repo_name}"
            )

        # Multi-host support
        res = backend.GogsBackend.parse_url(
            "https://gogs.example.org/owner/myrepo/releases"
        )
        self.assertEqual(res["name"], "myrepo")
        self.assertEqual(res["homepage"], "https://gogs.example.org/owner/myrepo")
        self.assertEqual(res["version_url"], "https://gogs.example.org/owner/myrepo")

        # Incomplete URLs pre-fill without raising exceptions
        partial_cases = [
            (
                "https://notabug.org/",
                {
                    "name": "",
                    "homepage": "https://notabug.org",
                    "backend": "Gogs",
                    "version_url": "https://notabug.org",
                    "version_scheme": "RPM",
                },
            ),
            (
                "https://notabug.org/libreboot",
                {
                    "name": "",
                    "homepage": "https://notabug.org/libreboot",
                    "backend": "Gogs",
                    "version_url": "https://notabug.org/libreboot",
                    "version_scheme": "RPM",
                },
            ),
            (
                "notabug.org",
                {
                    "name": "",
                    "homepage": "https://notabug.org",
                    "backend": "Gogs",
                    "version_url": "https://notabug.org",
                    "version_scheme": "RPM",
                },
            ),
            (
                "https://notabug.org/owner/.git",
                {
                    "name": "",
                    "homepage": "https://notabug.org/owner",
                    "backend": "Gogs",
                    "version_url": "https://notabug.org/owner",
                    "version_scheme": "RPM",
                },
            ),
            (
                "",
                {
                    "name": "",
                    "homepage": "",
                    "backend": "Gogs",
                    "version_url": "",
                    "version_scheme": "RPM",
                },
            ),
        ]
        for url, exp_partial in partial_cases:
            self.assertEqual(backend.GogsBackend.parse_url(url), exp_partial)


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(GogsBackendtests)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

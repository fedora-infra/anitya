# -*- coding: utf-8 -*-
#
# Copyright © 2023 Erol Keskin <erolkeskin.dev@gmail.com>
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
Anitya tests for the Gitea backend.
"""

import unittest
from unittest import mock

import anitya.lib.backends.gitea as backend
from anitya.db import models
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "Gitea"


class GiteaBackendtests(DatabaseTestCase):
    """Gitea backend tests."""

    def setUp(self):
        """Set up the environment, ran before every tests."""
        super().setUp()

        create_distro(self.session)
        self.create_project()

    def create_project(self):
        """Create some basic projects to work with."""
        self.projects = {}

        project = models.Project(
            name="freedroid",
            homepage="https://codeberg.org/freedroid/freedroid-src.git",
            backend=BACKEND,
        )
        self.session.add(project)
        self.projects["valid_with_homepage"] = project

        project = models.Project(
            name="forgejo",
            homepage="https://forgejo.org/",
            version_url="https://codeberg.org/forgejo/forgejo",
            backend=BACKEND,
            releases_only=True,
        )
        self.session.add(project)
        self.projects["valid_with_version_url"] = project

        project = models.Project(
            name="invalid url",
            backend=BACKEND,
            homepage="https://gitea.com/project_with_malformed_url",
        )
        self.session.add(project)
        self.projects["invalid_homepage"] = project

        project = models.Project(
            name="invalid project",
            backend=BACKEND,
            homepage="https://gitea.com/project_with_malformed_url/invalid_project",
        )
        self.session.add(project)
        self.projects["invalid_owner_repo"] = project

        self.session.commit()

    def test_get_version(self):
        """Test the get_version function of the Gitea backend."""

        project = self.projects["valid_with_homepage"]
        exp = "1.0"
        obs = backend.GiteaBackend.get_version(project)
        self.assertEqual(obs, exp)

        project = self.projects["valid_with_version_url"]
        exp = "v1.20.4-0"
        obs = backend.GiteaBackend.get_version(project)
        self.assertEqual(obs, exp)

        project = self.projects["invalid_homepage"]
        self.assertRaises(
            AnityaPluginException, backend.GiteaBackend.get_version, project
        )

    def test_get_version_url_project_homepage_only(self):
        """
        Assert that correct url is returned
        when only homepage is specified
        """

        project = self.projects["valid_with_homepage"]
        exp = "https://codeberg.org/api/v1/repos/freedroid/freedroid-src/tags"
        obs = backend.GiteaBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_project_slash_homepage(self):
        """
        Assert that correct url is returned
        when homepage is ending with slash
        """

        project = models.Project(homepage="https://codeberg.org/dnkl/foot/")
        exp = "https://codeberg.org/api/v1/repos/dnkl/foot/tags"
        obs = backend.GiteaBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_project_version_url_only(self):
        """
        Assert that correct url is returned
        when only version_url is specified
        """

        project = self.projects["valid_with_version_url"]
        exp = "https://codeberg.org/api/v1/repos/forgejo/forgejo/releases"
        obs = backend.GiteaBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_project_slash_version_url(self):
        """
        Assert that correct url is returned
        when version_url is ending with slash
        """
        project = models.Project(version_url="https://codeberg.org/dnkl/foot/")
        exp = "https://codeberg.org/api/v1/repos/dnkl/foot/tags"
        obs = backend.GiteaBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_project_invalid_homepage(self):
        """
        Assert that empty url is returned
        when project has invalid url
        """

        project = self.projects["invalid_homepage"]
        obs = backend.GiteaBackend.get_version_url(project)

        self.assertEqual(obs, "")

    def test_get_version_url_project_subpaths(self):
        """Assert that get_version_url handles subpaths and query strings correctly."""
        project = models.Project(
            version_url="https://codeberg.org/forgejo/forgejo/releases",
            releases_only=True,
        )
        exp = "https://codeberg.org/api/v1/repos/forgejo/forgejo/releases"
        self.assertEqual(backend.GiteaBackend.get_version_url(project), exp)

        project = models.Project(
            version_url="https://codeberg.org/forgejo/forgejo/tags"
        )
        exp = "https://codeberg.org/api/v1/repos/forgejo/forgejo/tags"
        self.assertEqual(backend.GiteaBackend.get_version_url(project), exp)

        # Schemeless version_url
        project = models.Project(version_url="codeberg.org/forgejo/forgejo/tags")
        self.assertEqual(backend.GiteaBackend.get_version_url(project), exp)

        project = models.Project(
            version_url="https://codeberg.org/forgejo/forgejo/src/branch/main"
        )
        self.assertEqual(backend.GiteaBackend.get_version_url(project), exp)

        project = models.Project(
            version_url="https://codeberg.org/forgejo/forgejo?tab=activity#readme"
        )
        self.assertEqual(backend.GiteaBackend.get_version_url(project), exp)

        project = models.Project(version_url="", homepage="")
        self.assertEqual(backend.GiteaBackend.get_version_url(project), "")

    def test_get_versions_project_homepage_only(self):
        """
        Assert that correct versions are returned
        when only homepage is specified
        """

        project = self.projects["valid_with_homepage"]
        exp = [
            "0.10.4+",
            "0.11rc1",
            "0.11",
            "0.12rc1",
            "0.12",
            "0.13rc1",
            "0.13rc2",
            "0.13",
            "0.14rc1",
            "0.14rc3",
            "0.14",
            "0.14.1",
            "0.15rc1",
            "0.15rc2",
            "0.15",
            "0.15.1",
            "0.16rc1",
            "0.16rc2",
            "0.16rc3",
            "0.16",
            "0.16.1",
            "1.0rc1",
            "1.0rc2",
            "1.0rc3",
            "1.0",
        ]
        obs = backend.GiteaBackend.get_ordered_versions(project)

        self.assertEqual(obs, exp)

    def test_get_versions_project_version_url_only(self):
        """
        Assert that correct versions are returned
        when only version_url is specified
        """

        project = self.projects["valid_with_version_url"]
        exp = [
            "v1.18.0-rc0",
            "v1.18.0-rc1-2",
            "v1.18.0-rc1-1",
            "v1.18.0-rc1",
            "v1.18.0-0",
            "v1.18.0-1",
            "v1.18.1-0",
            "v1.18.2-0",
            "v1.18.2-1",
            "v1.18.3-0",
            "v1.18.3-1",
            "v1.18.3-2",
            "v1.18.5-0",
            "v1.19.0-2",
            "v1.19.0-3",
            "v1.19.1-0",
            "v1.19.2-0",
            "v1.19.3-0",
            "v1.19.4-0",
            "v1.20.1-0",
            "v1.20.2-0",
            "v1.20.3-0",
            "v1.20.4-0",
        ]
        obs = backend.GiteaBackend.get_ordered_versions(project)
        self.assertEqual(obs, exp)

    def test_get_versions_project_invalid_homepage(self):
        """
        Assert that exception is thrown
        when invalid homepage is specified
        """

        project = self.projects["invalid_homepage"]
        self.assertRaises(
            AnityaPluginException, backend.GiteaBackend.get_versions, project
        )

    def test_get_versions_project_invalid_owner_repo(self):
        """
        Assert that exception is thrown
        when invalid owner/repository is specified
        """

        project = self.projects["invalid_owner_repo"]
        self.assertRaises(
            AnityaPluginException, backend.GiteaBackend.get_versions, project
        )

    def test_get_versions_fetches_all_pages(self):
        """Assert all pages of tags are returned before filtering."""
        project = models.Project(
            name="repo",
            homepage="https://codeberg.org/owner/repo",
            backend=BACKEND,
            version_filter="exclude",
        )
        first_page = [{"name": f"exclude-{index}"} for index in range(50)]
        second_page = [{"name": "keep"}]
        responses = []
        for page_versions in (first_page, second_page):
            response = mock.Mock(status_code=200, reason="OK")
            response.json.return_value = page_versions
            responses.append(response)

        with mock.patch.object(
            backend.GiteaBackend, "call_url", side_effect=responses
        ) as call_url:
            versions = backend.GiteaBackend.get_versions(project)

        self.assertEqual(versions, ["keep"])
        self.assertEqual(
            call_url.call_args_list,
            [
                mock.call(
                    "https://codeberg.org/api/v1/repos/owner/repo/tags"
                    "?limit=50&page=1"
                ),
                mock.call(
                    "https://codeberg.org/api/v1/repos/owner/repo/tags"
                    "?limit=50&page=2"
                ),
            ],
        )

    def test_is_url_valid(self):
        """Test the is_url_valid function of the Gitea backend."""
        valid_urls = [
            "https://codeberg.org/freedroid/freedroid-src.git",
            "http://codeberg.org/freedroid/freedroid-src.git",
            "https://www.codeberg.org/forgejo/forgejo",
            "codeberg.org/freedroid/freedroid-src.git",
        ]
        for url in valid_urls:
            self.assertTrue(backend.GiteaBackend.is_url_valid(url))

        invalid_urls = [
            "",
            "https://example.com",
            "http://example.com/foo/bar",
            "https://codeberg.org.attacker.com/forgejo/forgejo",
            "codeberg.org.attacker.com/forgejo/forgejo",
            "https://codeberg.org@attacker.com/forgejo/forgejo",
            "ftp://codeberg.org/forgejo/forgejo",
        ]
        for url in invalid_urls:
            self.assertFalse(backend.GiteaBackend.is_url_valid(url))

    def test_parse_url(self):
        """Test the parse_url function of the Gitea backend."""
        output = backend.GiteaBackend.parse_url(
            "https://codeberg.org/freedroid/freedroid-src.git/"
        )
        exp = {
            "name": "freedroid-src",
            "homepage": "https://codeberg.org/freedroid/freedroid-src.git/",
            "backend": "Gitea",
            "version_url": "https://codeberg.org/freedroid/freedroid-src.git/",
            "version_scheme": "RPM",
        }
        self.assertEqual(output, exp)

        output = backend.GiteaBackend.parse_url("https://codeberg.org/forgejo/forgejo")
        exp = {
            "name": "forgejo",
            "homepage": "https://codeberg.org/forgejo/forgejo",
            "backend": "Gitea",
            "version_url": "https://codeberg.org/forgejo/forgejo",
            "version_scheme": "RPM",
        }
        self.assertEqual(output, exp)

        # Test subpaths and query strings
        subpath_urls = [
            "https://codeberg.org/forgejo/forgejo/releases",
            "https://codeberg.org/forgejo/forgejo/tags",
            "https://codeberg.org/forgejo/forgejo/src/branch/main",
            "https://codeberg.org/forgejo/forgejo/commits/branch/main",
            "https://codeberg.org/forgejo/forgejo?tab=activity#readme",
        ]
        for url in subpath_urls:
            self.assertEqual(backend.GiteaBackend.parse_url(url), exp)

        # Test http and schemeless
        res_http = backend.GiteaBackend.parse_url("http://codeberg.org/forgejo/forgejo")
        self.assertEqual(res_http["name"], "forgejo")
        self.assertEqual(res_http["homepage"], "http://codeberg.org/forgejo/forgejo")

        res_no_scheme = backend.GiteaBackend.parse_url("codeberg.org/forgejo/forgejo")
        self.assertEqual(res_no_scheme["name"], "forgejo")
        self.assertEqual(res_no_scheme["homepage"], "codeberg.org/forgejo/forgejo")

    def test_parse_url_directory_prefill(self):
        """Test that parse_url pre-fills empty fields for incomplete URLs."""
        incomplete_urls = [
            "",
            "https://codeberg.org/",
            "https://codeberg.org/forgejo",
            "codeberg.org",
        ]
        exp = {
            "name": "",
            "homepage": "https://codeberg.org/",
            "backend": "Gitea",
            "version_url": "",
            "version_scheme": "RPM",
        }
        for url in incomplete_urls:
            with self.subTest(url=url):
                self.assertEqual(backend.GiteaBackend.parse_url(url), exp)

    def test_parse_url_preserves_repository_name(self):
        """Test that parse_url removes only a literal .git suffix and slashes."""
        cases = {
            "widget": "widget",
            "widget.git": "widget",
            "widget.git/": "widget",
            "git": "git",
            "git.git": "git",
            "waiting": "waiting",
        }
        for slug, exp_name in cases.items():
            with self.subTest(slug=slug):
                url = "https://codeberg.org/example/" + slug
                output = backend.GiteaBackend.parse_url(url)
                exp = {
                    "name": exp_name,
                    "homepage": url,
                    "backend": "Gitea",
                    "version_url": url,
                    "version_scheme": "RPM",
                }
                self.assertEqual(output, exp)


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(GiteaBackendtests)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

# -*- coding: utf-8 -*-
#
# Copyright © 2018  Red Hat, Inc.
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
Anitya tests for the GitLab backend.
"""

import unittest

import mock

import anitya.lib.backends.gitlab as backend
from anitya.db import models
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "GitLab"


class GitlabBackendtests(DatabaseTestCase):
    """Gitlab backend tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        create_distro(self.session)
        self.create_project()

    def create_project(self):
        """Create some basic projects to work with."""
        project = models.Project(
            name="gnome-video-arcade",
            homepage="https://gitlab.gnome.org/GNOME/gnome-video-arcade",
            version_url="https://gitlab.gnome.org/GNOME/gnome-video-arcade",
            backend=BACKEND,
        )
        self.session.add(project)

        project = models.Project(
            name="foobar",
            homepage="https://gitlab.com/foo/bar",
            version_url="https://gitlab.com/foo/bar",
            backend=BACKEND,
        )
        self.session.add(project)

        project = models.Project(
            name="xonotic",
            homepage="https://gitlab.com/xonotic/xonotic",
            backend=BACKEND,
        )
        self.session.add(project)

        project = models.Project(
            name="project_1",
            homepage="https://gitlab.com/Shukat/project_1",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

    def test_get_version(self):
        """Test the get_version function of the gitlab backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = "0.8.8"
        obs = backend.GitlabBackend.get_version(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.GitlabBackend.get_version, project
        )

        pid = 3
        project = models.Project.get(self.session, pid)
        exp = "xonotic-v0.8.2"
        obs = backend.GitlabBackend.get_version(project)
        self.assertEqual(obs, exp)

    def test_get_version_url_project_version_url(self):
        """
        Assert that correct url is returned when
        project version url is specified.
        """
        project = models.Project(
            name="test",
            homepage="http://example.org",
            version_url="https://gitlab.com/test/test",
            backend=BACKEND,
        )
        exp = "https://gitlab.com/api/v4/projects/test%2Ftest/repository/tags"

        obs = backend.GitlabBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_project_homepage_only(self):
        """
        Assert that correct url is returned when only
        project homepage is specified.
        """
        project = models.Project(
            name="test", homepage="https://gitlab.com/test/test", backend=BACKEND
        )
        exp = "https://gitlab.com/api/v4/projects/test%2Ftest/repository/tags"

        obs = backend.GitlabBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_project_version_url_subgroup(self):
        """
        Assert that the correct URL is returned when
        a project version url is specified for a
        subgrouped project.
        """
        project = models.Project(
            name="test",
            homepage="http://example.org",
            version_url="https://gitlab.com/group/subgroup/test",
            backend=BACKEND,
        )
        exp = (
            "https://gitlab.com/api/v4/projects/group%2Fsubgroup%2Ftest/repository/tags"
        )

        obs = backend.GitlabBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_project_homepage_only_subgroup(self):
        """
        Assert that the correct url is returned when
        only a project homepage is specified for a
        subgrouped project.
        """
        project = models.Project(
            name="test",
            homepage="https://gitlab.com/group/subgroup/test",
            backend=BACKEND,
        )
        exp = (
            "https://gitlab.com/api/v4/projects/group%2Fsubgroup%2Ftest/repository/tags"
        )

        obs = backend.GitlabBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_project_wrong_homepage(self):
        """
        Assert that empty url is returned when
        project homepage is wrong.
        """
        project = models.Project(
            name="test", homepage="https://example.org", backend=BACKEND
        )
        exp = ""

        obs = backend.GitlabBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_versions(self):
        """Test the get_versions function of the gitlab backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = [
            "pcl-0.0.24",
            "pcl-0.0.25",
            "0.1",
            "0.1.1",
            "0.1.2",
            "0.1.3",
            "0.1.4",
            "0.2.0",
            "0.3.0",
            "0.4",
            "0.4.1",
            "0.4.2",
            "0.4.3",
            "0.4.4",
            "0.4.5",
            "0.4.5.1",
            "0.5.0",
            "0.5.1",
            "0.5.2",
            "0.5.3",
            "0.5.4",
            "0.5.5",
            "0.5.6",
            "0.6.0",
            "0.6.1",
            "0.6.1.1",
            "0.6.2",
            "0.6.3",
            "0.6.4",
            "0.6.5",
            "0.6.6",
            "0.6.7",
            "0.6.8",
            "0.7.0",
            "0.7.1",
            "0.8.0",
            "0.8.1",
            "0.8.2",
            "0.8.3",
            "0.8.4",
            "0.8.5",
            "0.8.6",
            "0.8.7",
            "0.8.8",
        ]
        obs = backend.GitlabBackend.get_ordered_versions(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.GitlabBackend.get_versions, project
        )

        pid = 3
        project = models.Project.get(self.session, pid)
        exp = [
            "xonotic-v0.1.0preview",
            "xonotic-v0.5.0",
            "xonotic-v0.6.0",
            "xonotic-v0.7.0",
            "xonotic-v0.8.0",
            "xonotic-v0.8.1",
            "xonotic-v0.8.2",
        ]
        obs = backend.GitlabBackend.get_ordered_versions(project)
        self.assertEqual(obs, exp)

        project = models.Project(name="foobar", homepage="", backend=BACKEND)
        self.assertRaises(
            AnityaPluginException, backend.GitlabBackend.get_versions, project
        )

    def test_get_versions_no_version_retrieved(self):
        """Test the get_versions function of the gitlab backend
        with project which doesn't have any tag.
        """
        pid = 4
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.GitlabBackend.get_versions, project
        )

    def test_get_versions_not_modified(self):
        """Assert that not modified response is handled correctly"""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp_url = (
            "https://gitlab.gnome.org/api/v4/projects/GNOME%2Fgnome-video-arcade/"
            "repository/tags"
        )

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(status_code=304)
            versions = backend.GitlabBackend.get_versions(project)

            m_call.assert_called_with(exp_url, last_change=None)
            self.assertEqual(versions, [])

    def test_get_versions_follows_pagination(self):
        """Assert that tags from every GitLab API page are returned."""
        project = models.Project.get(self.session, 1)
        url = (
            "https://gitlab.gnome.org/api/v4/projects/GNOME%2Fgnome-video-arcade/"
            "repository/tags"
        )
        first_page = mock.Mock(status_code=200)
        first_page.headers = {"X-Next-Page": "2"}
        first_page.json.return_value = [{"name": f"0.8.{patch}"} for patch in range(20)]
        second_page = mock.Mock(status_code=200)
        second_page.headers = {"X-Next-Page": ""}
        second_page.json.return_value = [{"name": "0.9.0"}]

        with mock.patch(
            "anitya.lib.backends.BaseBackend.call_url",
            side_effect=[first_page, second_page],
        ) as m_call:
            versions = backend.GitlabBackend.get_versions(project)

        self.assertEqual(len(versions), 21)
        self.assertIn("0.9.0", versions)
        self.assertEqual(
            [call.args[0] for call in m_call.call_args_list],
            [url, f"{url}?page=2"],
        )

    def test_get_versions_pagination_error(self):
        """Assert that an error fetching a later page is reported."""
        project = models.Project.get(self.session, 1)
        first_page = mock.Mock(status_code=200)
        first_page.headers = {"X-Next-Page": "2"}
        first_page.json.return_value = [{"name": "0.1.0"}]
        second_page = mock.Mock(status_code=500, reason="Internal Server Error")

        with mock.patch(
            "anitya.lib.backends.BaseBackend.call_url",
            side_effect=[first_page, second_page],
        ):
            with self.assertRaisesRegex(
                AnityaPluginException, "Server responded with status"
            ):
                backend.GitlabBackend.get_versions(project)

    def test_is_url_valid(self):
        """Test the is_url_valid function of the GitLab backend."""
        valid_urls = [
            "https://gitlab.gnome.org/GNOME/gnome-video-arcade",
            "http://gitlab.gnome.org/GNOME/gnome-video-arcade",
            "gitlab.gnome.org/GNOME/gnome-video-arcade",
            "https://gitlab.com/xonotic/xonotic",
            "http://gitlab.com/xonotic/xonotic",
            "gitlab.com/xonotic/xonotic",
            "https://www.gitlab.com/xonotic/xonotic",
            "https://code.gitlab.example.org/owner/repo",
        ]
        for url in valid_urls:
            self.assertTrue(backend.GitlabBackend.is_url_valid(url))

        invalid_urls = [
            "https://example.com",
            "http://example.com/gitlab.com",
        ]
        for url in invalid_urls:
            self.assertFalse(backend.GitlabBackend.is_url_valid(url))

    def test_get_version_url_sanitization(self):
        """Test that get_version_url sanitizes trailing slashes, .git and subpaths."""
        cases = [
            "https://gitlab.com/test/repo/",
            "http://gitlab.com/test/repo",
            "gitlab.com/test/repo",
            "https://gitlab.com/test/repo.git",
            "https://gitlab.com/test/repo/-/tags",
            "https://gitlab.com/test/repo/-/releases",
            "https://gitlab.com/test/repo/-/tree/main",
            "https://gitlab.com/test/repo/-/tags?sort=updated_desc",
            "https://gitlab.com/test/repo/tags",
            "https://gitlab.com/test/repo/releases",
            "https://gitlab.com/test/repo/tree/main",
            "https://gitlab.com/test/repo/commits/main",
            "https://gitlab.com/test/repo/commit/1234567890",
            "https://gitlab.com/test/repo/blob/main/README.md",
            "https://gitlab.com/test/repo/archive/v1.0.tar.gz",
            "https://gitlab.com/test/repo/raw/main/file.txt",
            "https://gitlab.com/test/repo/issues",
            "https://gitlab.com/test/repo/merge_requests",
        ]
        exp = "https://gitlab.com/api/v4/projects/test%2Frepo/repository/tags"
        for url in cases:
            project = models.Project(
                name="repo",
                homepage="http://example.org",
                version_url=url,
                backend=BACKEND,
            )
            self.assertEqual(backend.GitlabBackend.get_version_url(project), exp)

        # Also test homepage fallback when version_url is not set
        project_homepage = models.Project(
            name="repo",
            homepage="https://gitlab.com/test/repo.git/",
            backend=BACKEND,
        )
        self.assertEqual(backend.GitlabBackend.get_version_url(project_homepage), exp)

    def test_parse_url(self):
        """Test the parse_url function of the GitLab backend."""
        exp = {
            "name": "xonotic",
            "homepage": "https://gitlab.com/xonotic/xonotic",
            "backend": "GitLab",
            "version_url": "https://gitlab.com/xonotic/xonotic",
            "version_scheme": "RPM",
        }
        for url in [
            "https://gitlab.com/xonotic/xonotic",
            "http://gitlab.com/xonotic/xonotic",
            "gitlab.com/xonotic/xonotic",
            "https://gitlab.com/xonotic/xonotic/",
            "https://gitlab.com/xonotic/xonotic.git",
            "https://gitlab.com/xonotic/xonotic/-/tags",
            "https://gitlab.com/xonotic/xonotic/-/releases",
            "https://gitlab.com/xonotic/xonotic/-/tree/master",
            "https://gitlab.com/xonotic/xonotic/-/tags?sort=updated_desc",
            "https://gitlab.com/xonotic/xonotic/tags",
            "https://gitlab.com/xonotic/xonotic/tree/master",
            "https://gitlab.com/xonotic/xonotic/blob/main/README.md",
            "https://gitlab.com/xonotic/xonotic/archive/v1.0.tar.gz",
            "https://gitlab.com/xonotic/xonotic/commit/abcdef",
            "https://gitlab.com/xonotic/xonotic/raw/master/README",
            "https://gitlab.com/xonotic/xonotic/issues",
            "https://gitlab.com/xonotic/xonotic/merge_requests",
        ]:
            self.assertEqual(backend.GitlabBackend.parse_url(url), exp)

        subgroup_url = "https://gitlab.gnome.org/GNOME/subgroup/gnome-video-arcade.git"
        exp_subgroup = {
            "name": "gnome-video-arcade",
            "homepage": "https://gitlab.gnome.org/GNOME/subgroup/gnome-video-arcade",
            "backend": "GitLab",
            "version_url": (
                "https://gitlab.gnome.org/GNOME/subgroup/gnome-video-arcade"
            ),
            "version_scheme": "RPM",
        }
        self.assertEqual(backend.GitlabBackend.parse_url(subgroup_url), exp_subgroup)

        # Test incomplete and non-GitLab URLs pre-fill without raising exceptions
        partial_cases = [
            (
                "https://example.com/foo/bar",
                {
                    "name": "bar",
                    "homepage": "https://example.com/foo/bar",
                    "backend": "GitLab",
                    "version_url": "https://example.com/foo/bar",
                    "version_scheme": "RPM",
                },
            ),
            (
                "https://gitlab.com",
                {
                    "name": "",
                    "homepage": "https://gitlab.com",
                    "backend": "GitLab",
                    "version_url": "https://gitlab.com",
                    "version_scheme": "RPM",
                },
            ),
            (
                "https://gitlab.com/",
                {
                    "name": "",
                    "homepage": "https://gitlab.com",
                    "backend": "GitLab",
                    "version_url": "https://gitlab.com",
                    "version_scheme": "RPM",
                },
            ),
            (
                "https://gitlab.com/owner",
                {
                    "name": "",
                    "homepage": "https://gitlab.com/owner",
                    "backend": "GitLab",
                    "version_url": "https://gitlab.com/owner",
                    "version_scheme": "RPM",
                },
            ),
            (
                "gitlab.com",
                {
                    "name": "",
                    "homepage": "https://gitlab.com",
                    "backend": "GitLab",
                    "version_url": "https://gitlab.com",
                    "version_scheme": "RPM",
                },
            ),
            (
                "",
                {
                    "name": "",
                    "homepage": "",
                    "backend": "GitLab",
                    "version_url": "",
                    "version_scheme": "RPM",
                },
            ),
        ]
        for url, expected in partial_cases:
            self.assertEqual(backend.GitlabBackend.parse_url(url), expected)


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(GitlabBackendtests)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

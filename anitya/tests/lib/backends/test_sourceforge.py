# -*- coding: utf-8 -*-
#
# Copyright © 2014  Red Hat, Inc.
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
anitya tests for the custom backend.
"""

import unittest
from unittest import mock

import anitya.lib.backends.sourceforge as backend
from anitya.db import models
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "Sourceforge"


class SourceforgeBackendtests(DatabaseTestCase):
    """Sourceforge backend tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        create_distro(self.session)
        self.create_project()

    def create_project(self):
        """Create some basic projects to work with."""
        project = models.Project(
            name="filezilla",
            homepage="https://sourceforge.net/projects/filezilla/",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="foobar",
            homepage="https://sourceforge.net/projects/foobar",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="file-folder-ren",
            homepage="https://sourceforge.net/projects/file-folder-ren/",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

    def test_get_version(self):
        """Test the get_version function of the sourceforge backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = "3.31.0"
        obs = backend.SourceforgeBackend.get_version(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.SourceforgeBackend.get_version, project
        )

        pid = 3
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.SourceforgeBackend.get_version, project
        )

    def test_get_version_url(self):
        """
        Assert that correct url is returned.
        """
        project = models.Project(
            name="test",
            homepage="https://example.org",
            version_url="test_name",
            backend=BACKEND,
        )
        exp = "https://sourceforge.net/projects/test_name/rss"

        obs = backend.SourceforgeBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_missing_version_url(self):
        """
        Assert that correct url is returned when project version url
        is missing.
        """
        project = models.Project(
            name="test", homepage="https://example.org", backend=BACKEND
        )
        exp = "https://sourceforge.net/projects/test/rss"

        obs = backend.SourceforgeBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_version_url_plus(self):
        """
        Assert that correct url is returned when project version url
        contains '+'.
        """
        project = models.Project(
            name="test",
            homepage="https://example.org",
            version_url="test+name",
            backend=BACKEND,
        )
        exp = r"https://sourceforge.net/projects/test\+name/rss"

        obs = backend.SourceforgeBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_project_name_plus(self):
        """
        Assert that correct url is returned when project name
        contains '+'.
        """
        project = models.Project(
            name="test+", homepage="https://example.org", backend=BACKEND
        )
        exp = r"https://sourceforge.net/projects/test\+/rss"

        obs = backend.SourceforgeBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_versions(self):
        """Test the get_versions function of the sourceforge backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = [
            "3.25.0",
            "3.25.0-beta1",
            "3.25.0-rc1",
            "3.25.1",
            "3.25.2",
            "3.25.2-rc1",
            "3.26.0",
            "3.26.0-rc1",
            "3.26.1",
            "3.26.2",
            "3.27.0",
            "3.27.0-rc1",
            "3.27.0.1",
            "3.27.1",
            "3.28.0",
            "3.28.0-rc1",
            "3.29.0",
            "3.29.0-rc1",
            "3.30.0",
            "3.30.0-rc1",
            "3.31.0",
            "3.31.0-rc1",
        ]
        obs = backend.SourceforgeBackend.get_ordered_versions(project)
        self.assertEqual(sorted(obs), exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.SourceforgeBackend.get_versions, project
        )

        pid = 3
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.SourceforgeBackend.get_versions, project
        )

    def test_get_versions_treats_project_name_literally(self):
        """Assert regex metacharacters in project names are treated literally."""
        project = models.Project(
            name="foo.bar",
            homepage="https://sourceforge.net/projects/foo.bar/",
            version_url="foo.bar",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        response = mock.Mock(status_code=200)
        response.text = "fooXbar-1.0.tar.gz foo.bar-2.0.tar.gz"
        with mock.patch(
            "anitya.lib.backends.BaseBackend.call_url", return_value=response
        ):
            versions = backend.SourceforgeBackend.get_versions(project)

        self.assertEqual(versions, ["2.0"])

    def test_get_version_url_full_url(self):
        """Assert that correct url is returned when version_url is a full URL."""
        project = models.Project(
            name="filezilla",
            homepage="https://example.org",
            version_url="https://sourceforge.net/projects/filezilla/",
            backend=BACKEND,
        )
        exp = "https://sourceforge.net/projects/filezilla/rss"
        obs = backend.SourceforgeBackend.get_version_url(project)
        self.assertEqual(obs, exp)

        # With http and subpath
        project.version_url = "http://sourceforge.net/projects/filezilla/files"
        obs = backend.SourceforgeBackend.get_version_url(project)
        self.assertEqual(obs, exp)

    def test_get_version_url_schemeless_and_invalid(self):
        """Assert schemeless, www, query/fragment, and invalid URLs are handled."""
        exp = "https://sourceforge.net/projects/filezilla/rss"

        # Schemeless SourceForge version_url with query and fragment
        project = models.Project(
            name="filezilla",
            version_url="sourceforge.net/projects/filezilla?source=navbar#top",
            backend=BACKEND,
        )
        self.assertEqual(backend.SourceforgeBackend.get_version_url(project), exp)

        # www.sourceforge.net version_url
        project.version_url = "https://www.sourceforge.net/projects/filezilla/"
        self.assertEqual(backend.SourceforgeBackend.get_version_url(project), exp)

        # Plain name with query/fragment
        project.version_url = "filezilla?source=navbar#top"
        self.assertEqual(backend.SourceforgeBackend.get_version_url(project), exp)

        # Spoofed/attacker domain in version_url
        project.version_url = "https://evil-sourceforge.net/projects/filezilla"
        self.assertEqual(backend.SourceforgeBackend.get_version_url(project), "")

        # Incomplete SourceForge projects URL
        project.version_url = "https://sourceforge.net/projects/"
        self.assertEqual(backend.SourceforgeBackend.get_version_url(project), "")

        # Missing both version_url and name
        project.version_url = ""
        project.name = ""
        self.assertEqual(backend.SourceforgeBackend.get_version_url(project), "")

    def test_is_url_valid(self):
        """Test the is_url_valid function of the Sourceforge backend."""
        valid_urls = [
            "https://sourceforge.net/projects/filezilla/",
            "http://sourceforge.net/projects/filezilla",
            "sourceforge.net/projects/filezilla",
            "https://www.sourceforge.net/projects/filezilla",
            "  HTTPS://SourceForge.net/projects/filezilla  ",
            "https://sourceforge.net/projects/",
        ]
        for url in valid_urls:
            self.assertTrue(backend.SourceforgeBackend.is_url_valid(url))

        invalid_urls = [
            "",
            "   ",
            "https://example.com",
            "https://github.com/foo/bar",
            "ftp://sourceforge.net/projects/filezilla",
            "https://evil-sourceforge.net/projects/filezilla",
            "https://sourceforge.net.attacker.com/projects/filezilla",
            "https://example.com/?q=sourceforge.net/projects",
            "https://sourceforge.net/",
            "https://sourceforge.net/p/ubuntuzilla/ubuntuzilla",
            "https://sourceforge.net/projects-evil/filezilla",
        ]
        for url in invalid_urls:
            self.assertFalse(backend.SourceforgeBackend.is_url_valid(url))

    def test_parse_url(self):
        """Test the parse_url function of the Sourceforge backend."""
        exp = {
            "name": "filezilla",
            "homepage": "https://sourceforge.net/projects/filezilla/",
            "backend": "Sourceforge",
            "version_url": "filezilla",
            "version_scheme": "RPM",
        }
        urls = [
            "https://sourceforge.net/projects/filezilla",
            "https://sourceforge.net/projects/filezilla/",
            "http://sourceforge.net/projects/filezilla",
            "sourceforge.net/projects/filezilla",
            "https://www.sourceforge.net/projects/filezilla",
            "https://sourceforge.net/projects/filezilla/files/",
            "https://sourceforge.net/projects/filezilla/reviews/",
            "https://sourceforge.net/projects/filezilla/support/",
            "https://sourceforge.net/projects/filezilla?source=navbar#reviews",
            "https://sourceforge.net/filezilla",
        ]
        for url in urls:
            self.assertEqual(backend.SourceforgeBackend.parse_url(url), exp)

    def test_parse_url_directory_prefill(self):
        """Test that root or incomplete SourceForge URLs pre-fill safely."""
        directory_urls = [
            "",
            "https://sourceforge.net/",
            "https://sourceforge.net/projects",
            "https://sourceforge.net/projects/",
            "sourceforge.net",
        ]
        exp = {
            "name": "",
            "homepage": "https://sourceforge.net/",
            "backend": "Sourceforge",
            "version_url": "",
            "version_scheme": "RPM",
        }
        for url in directory_urls:
            with self.subTest(url=url):
                self.assertEqual(backend.SourceforgeBackend.parse_url(url), exp)


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(SourceforgeBackendtests)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

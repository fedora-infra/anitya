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
anitya tests for the GNU backend.
"""

import unittest

import mock

import anitya.lib.backends.gnu as backend
from anitya.db import models
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "GNU project"


class GnuBackendtests(DatabaseTestCase):
    """GNU backend tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        create_distro(self.session)
        self.create_project()

    def create_project(self):
        """Create some basic projects to work with."""
        project = models.Project(
            name="gnash",
            homepage="https://www.gnu.org/software/gnash/",
            version_url="https://ftp.gnu.org/pub/gnu/gnash/",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="fake",
            homepage="https://pypi.python.org/pypi/repo_manager_fake",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="subsurface",
            homepage="https://subsurface-divelog.org/",
            version_url="https://subsurface-divelog.org/downloads/",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

    def test_custom_get_version(self):
        """Test the get_version function of the custom backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = "0.8.10"
        obs = backend.GnuBackend.get_version(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.GnuBackend.get_version, project
        )

        pid = 3
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.GnuBackend.get_version, project
        )

    def test_get_version_url(self):
        """Assert that correct url is returned."""
        project = models.Project(
            name="test", homepage="http://example.org", backend=BACKEND
        )
        exp = "https://ftpmirror.gnu.org/test/"

        obs = backend.GnuBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_custom_get_versions(self):
        """Test the get_versions function of the custom backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = [
            "0.7.1",
            "0.7.2",
            "0.8.0",
            "0.8.1",
            "0.8.2",
            "0.8.3",
            "0.8.4",
            "0.8.5",
            "0.8.6",
            "0.8.7",
            "0.8.8",
            "0.8.9",
            "0.8.10",
        ]
        obs = backend.GnuBackend.get_ordered_versions(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.GnuBackend.get_version, project
        )

        pid = 3
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.GnuBackend.get_version, project
        )

    def test_get_versions_not_modified(self):
        """Assert that not modified response is handled correctly"""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp_url = "https://ftpmirror.gnu.org/gnash/"

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(status_code=304)
            versions = backend.GnuBackend.get_versions(project)

            m_call.assert_called_with(exp_url, last_change=None)
            self.assertEqual(versions, [])

    def test_get_versions_server_error(self):
        """Assert that exception is raised when server returns non-200/304 status code"""
        pid = 1
        project = models.Project.get(self.session, pid)

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(
                status_code=500, reason="Internal Server Error"
            )
            with self.assertRaises(AnityaPluginException) as ctx:
                backend.GnuBackend.get_versions(project)
            self.assertIn("Server responded with status", str(ctx.exception))

    def test_is_url_valid(self):
        """Test the is_url_valid function of the GNU backend."""
        # Valid http / https / ftp URLs
        self.assertTrue(
            backend.GnuBackend.is_url_valid("https://ftpmirror.gnu.org/gnash/")
        )
        self.assertTrue(
            backend.GnuBackend.is_url_valid("http://ftpmirror.gnu.org/gnash/")
        )
        self.assertTrue(
            backend.GnuBackend.is_url_valid("https://ftp.gnu.org/gnu/gnash/")
        )
        self.assertTrue(
            backend.GnuBackend.is_url_valid("http://ftp.gnu.org/gnu/gnash/")
        )
        self.assertTrue(backend.GnuBackend.is_url_valid("ftp://ftp.gnu.org/gnu/sed/"))
        self.assertTrue(backend.GnuBackend.is_url_valid("ftp://ftpmirror.gnu.org/sed/"))
        self.assertTrue(
            backend.GnuBackend.is_url_valid("https://www.gnu.org/software/gnash/")
        )
        self.assertTrue(
            backend.GnuBackend.is_url_valid("http://www.gnu.org/software/gnash/")
        )
        self.assertTrue(
            backend.GnuBackend.is_url_valid("https://gnu.org/software/gnash/")
        )
        self.assertTrue(
            backend.GnuBackend.is_url_valid("http://gnu.org/software/gnash/")
        )

        # Schemeless URLs
        self.assertTrue(backend.GnuBackend.is_url_valid("ftpmirror.gnu.org/gnash/"))
        self.assertTrue(backend.GnuBackend.is_url_valid("ftp.gnu.org/gnu/sed/"))
        self.assertTrue(backend.GnuBackend.is_url_valid("www.gnu.org/software/gnash/"))
        self.assertTrue(backend.GnuBackend.is_url_valid("gnu.org/software/gnash/"))

        # Attacker and spoofed domains
        self.assertFalse(
            backend.GnuBackend.is_url_valid("https://ftpmirror.gnu.org.attacker.com")
        )
        self.assertFalse(
            backend.GnuBackend.is_url_valid("https://ftp.gnu.org.evil.com")
        )
        self.assertFalse(
            backend.GnuBackend.is_url_valid(
                "https://www.gnu.org.attacker.com/software/sed"
            )
        )
        self.assertFalse(
            backend.GnuBackend.is_url_valid("https://attacker.com/ftpmirror.gnu.org")
        )

        # Non-software or root paths on gnu.org / www.gnu.org
        self.assertFalse(
            backend.GnuBackend.is_url_valid("https://www.gnu.org/licenses/")
        )
        self.assertFalse(backend.GnuBackend.is_url_valid("https://www.gnu.org/"))
        self.assertFalse(backend.GnuBackend.is_url_valid("https://gnu.org/"))

        # Invalid URLs and schemes
        self.assertFalse(backend.GnuBackend.is_url_valid("https://example.com"))
        self.assertFalse(backend.GnuBackend.is_url_valid("git://ftp.gnu.org/gnu/sed"))
        self.assertFalse(backend.GnuBackend.is_url_valid(""))
        self.assertFalse(backend.GnuBackend.is_url_valid(None))

    def test_parse_url(self):
        """Test the parse_url function of the GNU backend."""
        cases = [
            ("https://ftpmirror.gnu.org/gnash/", "gnash"),
            ("https://ftpmirror.gnu.org/gnash", "gnash"),
            ("http://ftpmirror.gnu.org/gnash/", "gnash"),
            ("ftpmirror.gnu.org/gnash/", "gnash"),
            ("https://ftp.gnu.org/gnu/gnash/", "gnash"),
            ("ftp.gnu.org/gnu/sed/", "sed"),
            ("ftp://ftp.gnu.org/gnu/sed/", "sed"),
            ("http://ftp.gnu.org/pub/gnu/gnash/", "gnash"),
            ("https://ftp.gnu.org/gnu/gnash/gnash-0.8.10.tar.gz", "gnash"),
            ("https://ftp.gnu.org/gnu/gnash/gnash-0.8.10.tar.xz.sig", "gnash"),
            ("https://www.gnu.org/software/gnash/", "gnash"),
            ("https://gnu.org/software/gnash/", "gnash"),
            ("www.gnu.org/software/gnash/", "gnash"),
            ("gnu.org/software/gnash/", "gnash"),
            ("http://www.gnu.org/software/gnash/manual/", "gnash"),
            ("https://ftpmirror.gnu.org/gnash?tab=files#readme", "gnash"),
        ]
        for url, exp_name in cases:
            with self.subTest(url=url):
                output = backend.GnuBackend.parse_url(url)
                exp = {
                    "name": exp_name,
                    "homepage": f"https://ftpmirror.gnu.org/{exp_name}/",
                    "backend": "GNU project",
                    "version_url": f"https://ftpmirror.gnu.org/{exp_name}/",
                    "version_scheme": "RPM",
                }
                self.assertEqual(output, exp)

    def test_parse_url_directory_and_root(self):
        """Test parse_url with directory-only and root URLs."""
        root_cases = [
            "https://ftpmirror.gnu.org/",
            "https://ftpmirror.gnu.org",
            "https://ftp.gnu.org/gnu/",
            "https://ftp.gnu.org/pub/",
            "https://www.gnu.org/software/",
            "https://ftp.gnu.org/pub/gnu/",
        ]
        expected = {
            "name": "",
            "homepage": "https://ftpmirror.gnu.org/",
            "backend": "GNU project",
            "version_url": "https://ftpmirror.gnu.org/",
            "version_scheme": "RPM",
        }
        for url in root_cases:
            with self.subTest(url=url):
                self.assertEqual(backend.GnuBackend.parse_url(url), expected)

    @mock.patch(
        "anitya.lib.backends.gnu.GnuBackend.call_url",
        return_value=mock.Mock(
            status_code=200,
            text='<a href="gtk+-3.24.0.tar.xz">gtk+-3.24.0.tar.xz</a>',
        ),
    )
    def test_get_versions_escapes_project_name(self, mock_call_url):
        """Assert regex metacharacters in project.name are escaped."""
        project = models.Project(
            name="gtk+",
            homepage="https://ftpmirror.gnu.org/gtk+/",
            backend=BACKEND,
        )
        self.assertEqual(backend.GnuBackend.get_versions(project), ["3.24.0"])


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(GnuBackendtests)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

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
anitya tests for the debian backend.
"""

import unittest
from unittest import mock

import anitya.lib.backends.debian as backend
from anitya.db import models
from anitya.lib.backends import get_versions_by_regex_for_text
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "Debian project"


class DebianBackendtests(DatabaseTestCase):
    """Debian backend tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        create_distro(self.session)
        self.create_project()

    def create_project(self):
        """Create some basic projects to work with."""
        project = models.Project(
            name="guake",
            homepage="http://ftp.debian.org/debian/pool/main/g/guake/",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="foo", homepage="https://pecl.php.net/package/foo", backend=BACKEND
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="libgnupg-interface-perl",
            homepage="http://ftp.debian.org/debian/pool/main/"
            "libg/libgnupg-interface-perl/",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

    def test_get_version(self):
        """Test the get_version function of the debian backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = "0.7.2"
        obs = backend.DebianBackend.get_version(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.DebianBackend.get_version, project
        )

        pid = 3
        project = models.Project.get(self.session, pid)
        exp = "0.52"
        obs = backend.DebianBackend.get_version(project)
        self.assertEqual(obs, exp)

    def test_get_version_url(self):
        """Assert that correct url is returned."""
        project = models.Project(
            name="test",
            homepage="http://example.org",
            version_url="http://example.org/releases",
            backend=BACKEND,
        )
        exp = "http://ftp.debian.org/debian/pool/main/t/test/"

        obs = backend.DebianBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_lib_prefix(self):
        """
        Assert that correct url is returned when name contains lib prefix.
        """
        project = models.Project(
            name="libtest",
            homepage="http://example.org",
            version_url="http://example.org/releases",
            backend=BACKEND,
        )
        exp = "http://ftp.debian.org/debian/pool/main/libt/libtest/"

        obs = backend.DebianBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_versions(self):
        """Test the get_versions function of the debian backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = ["0.4.2", "0.4.3", "0.4.4", "0.5.0", "0.7.0", "0.7.2"]
        obs = backend.DebianBackend.get_ordered_versions(project)
        self.assertEqual(obs, exp)

    def test_get_versions_http_404(self):
        """
        Assert an exception is raised if the request results in a HTTP 404.
        """
        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.DebianBackend.get_version, project
        )

    def test_get_versions_no_z_release(self):
        """Assert the Debian backend handles versions in the format X.Y"""
        pid = 3
        project = models.Project.get(self.session, pid)
        exp = ["0.45", "0.50", "0.52"]
        obs = backend.DebianBackend.get_ordered_versions(project)
        self.assertEqual(obs, exp)

    def test_debian_regex_with_orig(self):
        """Assert Debian tarballs have the ".orig" string removed"""
        tarball_names = """
            Some Header
            libgnupg-interface-perl_0.45.orig.tar.gz
            libgnupg-interface-perl_0.46.orig.tar.gz

        """
        versions = get_versions_by_regex_for_text(
            tarball_names,
            "https://example.com",
            backend.DEBIAN_REGEX % {"name": "libgnupg-interface-perl"},
            models.Project.get(self.session, 3),
        )
        self.assertEqual(sorted(["0.45", "0.46"]), sorted(versions))

    def test_debian_regex_without_orig(self):
        """Assert Debian tarballs without the ".orig" string work"""
        tarball_names = """
            Some Header
            libgnupg-interface-perl_0.45.tar.gz
            libgnupg-interface-perl_0.46.tar.gz

        """
        versions = get_versions_by_regex_for_text(
            tarball_names,
            "https://example.com",
            backend.DEBIAN_REGEX % {"name": "libgnupg-interface-perl"},
            models.Project.get(self.session, 3),
        )
        self.assertEqual(sorted(["0.45", "0.46"]), sorted(versions))

    def test_is_url_valid(self):
        """Test the is_url_valid function of the debian backend."""
        self.assertTrue(
            backend.DebianBackend.is_url_valid(
                "https://ftp.debian.org/debian/pool/main/q/qpdf/"
            )
        )
        self.assertTrue(
            backend.DebianBackend.is_url_valid(
                "http://ftp.debian.org/debian/pool/main/q/qpdf/"
            )
        )
        self.assertTrue(
            backend.DebianBackend.is_url_valid(
                "ftp.debian.org/debian/pool/main/q/qpdf/"
            )
        )
        self.assertFalse(backend.DebianBackend.is_url_valid("https://example.com"))
        self.assertFalse(
            backend.DebianBackend.is_url_valid(
                "https://evil-ftp.debian.org/debian/pool/main/q/qpdf/"
            )
        )
        self.assertFalse(
            backend.DebianBackend.is_url_valid(
                "https://ftp.debian.org.attacker.com/debian/pool/main/q/qpdf/"
            )
        )

    def test_parse_url(self):
        """Test the parse_url function of the Debian backend."""
        cases = [
            ("https://ftp.debian.org/debian/pool/main/q/qpdf/", "qpdf", "main", "q"),
            ("http://ftp.debian.org/debian/pool/main/q/qpdf/", "qpdf", "main", "q"),
            ("ftp.debian.org/debian/pool/main/q/qpdf/", "qpdf", "main", "q"),
            ("https://ftp.debian.org/debian/pool/main/q/qpdf", "qpdf", "main", "q"),
            ("https://ftp.debian.org/debian/pool/main/qpdf", "qpdf", "main", "q"),
            (
                "https://ftp.debian.org/debian/pool/main/libg/libgnupg-interface-perl/",
                "libgnupg-interface-perl",
                "main",
                "libg",
            ),
            (
                "https://ftp.debian.org/debian/pool/main/q/qpdf/qpdf_11.5.0-1.dsc",
                "qpdf",
                "main",
                "q",
            ),
            (
                "https://ftp.debian.org/debian/pool/main/q/qpdf/qpdf_11.5.0.orig.tar.gz",
                "qpdf",
                "main",
                "q",
            ),
            (
                "https://ftp.debian.org/debian/pool/main/q/qpdf/qpdf_11.5.0-1.debian.tar.xz",
                "qpdf",
                "main",
                "q",
            ),
            (
                "https://ftp.debian.org/debian/pool/contrib/f/flashplugin-nonfree/",
                "flashplugin-nonfree",
                "contrib",
                "f",
            ),
            (
                "https://ftp.debian.org/debian/pool/main/q/qpdf?download#files",
                "qpdf",
                "main",
                "q",
            ),
            ("https://ftp.debian.org/other/qpdf", "qpdf", "main", "q"),
        ]
        for url, exp_name, exp_section, exp_short in cases:
            with self.subTest(url=url):
                output = backend.DebianBackend.parse_url(url)
                exp_homepage = (
                    f"http://ftp.debian.org/debian/pool/{exp_section}/"
                    f"{exp_short}/{exp_name}/"
                )
                exp = {
                    "name": exp_name,
                    "homepage": exp_homepage,
                    "backend": "Debian project",
                    "version_url": exp_homepage,
                    "version_scheme": "RPM",
                }
                self.assertEqual(output, exp)

    def test_parse_url_directory_prefill(self):
        """Test that partial or directory URLs pre-fill safely without crashing."""
        directory_urls = [
            ("https://ftp.debian.org", "ftp.debian.org"),
            ("https://ftp.debian.org/", "ftp.debian.org"),
            ("https://ftp.debian.org/debian/pool", ""),
            ("https://ftp.debian.org/debian/pool/", ""),
            ("https://ftp.debian.org/debian/pool/main/", "main"),
            ("https://ftp.debian.org/debian/pool/main/q/", "q"),
            ("", ""),
        ]
        for url, exp_name in directory_urls:
            with self.subTest(url=url):
                res = backend.DebianBackend.parse_url(url)
                self.assertEqual(res["name"], exp_name)
                self.assertEqual(res["backend"], "Debian project")
                self.assertEqual(res["version_scheme"], "RPM")

    @mock.patch(
        "anitya.lib.backends.BaseBackend.call_url",
        return_value='<a href="libsigc++_2.12.1.orig.tar.xz">libsigc++_2.12.1.orig.tar.xz</a>',
    )
    def test_get_versions_escapes_project_name(self, mock_call_url):
        """Assert regex metacharacters in project.name are escaped."""
        project = models.Project(
            name="libsigc++",
            homepage="http://ftp.debian.org/debian/pool/main/libs/libsigc++/",
            backend=BACKEND,
        )
        self.assertEqual(backend.DebianBackend.get_versions(project), ["2.12.1"])


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(DebianBackendtests)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

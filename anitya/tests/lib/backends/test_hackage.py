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
anitya tests for the Hackage backend.
"""

import unittest
from unittest import mock

import anitya.lib.backends.hackage as backend
from anitya.db import models
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "Hackage"


class HackageBackendtests(DatabaseTestCase):
    """Hackage backend tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        create_distro(self.session)
        self.create_project()

    def create_project(self):
        """Create some basic projects to work with."""
        project = models.Project(
            name="Biobase",
            homepage="https://hackage.haskell.org/package/Biobase",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="non-existent-package-that-does-not-exist",
            homepage="https://hackage.haskell.org/package/non-existent-package-that-does-not-exist",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

    def test_get_version(self):
        """Test the get_version function of the custom backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = "0.3.1.1"
        obs = backend.HackageBackend.get_version(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.HackageBackend.get_version, project
        )

    def test_get_version_url(self):
        """Assert that correct url is returned."""
        project = models.Project(
            name="test", homepage="http://example.org", backend=BACKEND
        )
        exp = "https://hackage.haskell.org/package/test"

        obs = backend.HackageBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_versions(self):
        """Test the get_versions function of the custom backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = ["0.3.1.1"]
        obs = backend.HackageBackend.get_ordered_versions(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.HackageBackend.get_version, project
        )

    def test_is_url_valid(self):
        """Test the is_url_valid function of the Hackage backend."""
        self.assertTrue(
            backend.HackageBackend.is_url_valid(
                "https://hackage.haskell.org/package/Hs2lib/"
            )
        )
        self.assertTrue(
            backend.HackageBackend.is_url_valid(
                "http://hackage.haskell.org/package/Hs2lib/"
            )
        )
        self.assertTrue(
            backend.HackageBackend.is_url_valid(
                "https://hackage.haskell.org/package/Biobase"
            )
        )
        self.assertTrue(
            backend.HackageBackend.is_url_valid("hackage.haskell.org/package/Biobase")
        )
        self.assertFalse(backend.HackageBackend.is_url_valid("https://example.com"))
        self.assertFalse(
            backend.HackageBackend.is_url_valid(
                "https://evil-hackage.haskell.org/package/Hs2lib"
            )
        )
        self.assertFalse(
            backend.HackageBackend.is_url_valid(
                "https://not-hackage.haskell.org/package/Hs2lib"
            )
        )
        self.assertFalse(
            backend.HackageBackend.is_url_valid(
                "https://hackage.haskell.org.attacker.com/package/Hs2lib"
            )
        )

    def test_parse_url(self):
        """Test the parse_url function of the Hackage backend."""
        cases = [
            ("https://hackage.haskell.org/package/Hs2lib", "Hs2lib"),
            ("https://hackage.haskell.org/package/Hs2lib/", "Hs2lib"),
            ("http://hackage.haskell.org/package/Hs2lib", "Hs2lib"),
            ("hackage.haskell.org/package/Hs2lib", "Hs2lib"),
            (
                "https://hackage.haskell.org/package/text-short-0.1.6",
                "text-short",
            ),
            (
                "https://hackage.haskell.org/package/Hs2lib/docs/",
                "Hs2lib",
            ),
            ("https://hackage.haskell.org/package/Hs2lib/src/", "Hs2lib"),
            (
                "https://hackage.haskell.org/package/Hs2lib?tab=overview",
                "Hs2lib",
            ),
            ("https://hackage.haskell.org/package/Hs2lib#readme", "Hs2lib"),
            ("https://hackage.haskell.org/Hs2lib", "Hs2lib"),
        ]
        for url, exp_name in cases:
            with self.subTest(url=url):
                output = backend.HackageBackend.parse_url(url)
                exp = {
                    "name": exp_name,
                    "homepage": f"https://hackage.haskell.org/package/{exp_name}",
                    "backend": "Hackage",
                    "version_url": f"https://hackage.haskell.org/package/{exp_name}",
                    "version_scheme": "RPM",
                }
                self.assertEqual(output, exp)

    def test_parse_url_directory_prefill(self):
        """Test that partial or directory Hackage URLs pre-fill safely without crashing."""
        directory_urls = [
            "https://hackage.haskell.org",
            "https://hackage.haskell.org/",
            "https://hackage.haskell.org/package",
            "https://hackage.haskell.org/package/",
            "hackage.haskell.org",
            "https://hackage.haskell.org/packages/archive",
        ]
        for url in directory_urls:
            with self.subTest(url=url):
                output = backend.HackageBackend.parse_url(url)
                exp = {
                    "name": "",
                    "homepage": "https://hackage.haskell.org/",
                    "backend": "Hackage",
                    "version_url": "https://hackage.haskell.org/",
                    "version_scheme": "RPM",
                }
                self.assertEqual(output, exp)

    @mock.patch(
        "anitya.lib.backends.BaseBackend.call_url",
        return_value='<a href="foo+bar-1.2.3.tar.gz">foo+bar-1.2.3.tar.gz</a>',
    )
    def test_get_versions_escapes_project_name(self, mock_call_url):
        """Assert regex metacharacters in project.name are escaped."""
        project = models.Project(
            name="foo+bar",
            homepage="https://hackage.haskell.org/package/foo+bar",
            backend=BACKEND,
        )
        self.assertEqual(backend.HackageBackend.get_versions(project), ["1.2.3"])


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(HackageBackendtests)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

# -*- coding: utf-8 -*-
#
# Copyright © 2015  Red Hat, Inc.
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
anitya tests for the Stackage backend.
"""

import unittest
import unittest.mock as mock

import anitya.lib.backends.stackage as backend
from anitya.db import models
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "Stackage"


class StackageBackendtests(DatabaseTestCase):
    """Stackage backend tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        create_distro(self.session)
        self.create_project()

    def create_project(self):
        """Create some basic projects to work with."""
        project = models.Project(
            name="cpphs",
            homepage="https://www.stackage.org/package/cpphs",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="nonexistent-package-xyz-12345",
            homepage="https://www.stackage.org/package/nonexistent-package-xyz-12345",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

    def test_get_version(self):
        """Test the get_version function of the Stackage backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = "1.20.10"
        obs = backend.StackageBackend.get_version(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.StackageBackend.get_version, project
        )

    def test_get_version_url(self):
        """
        Assert that correct url is returned.
        """
        project = models.Project(
            name="test", homepage="https://example.org", backend=BACKEND
        )
        exp = "https://www.stackage.org/package/test"

        obs = backend.StackageBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_versions(self):
        """Test the get_versions function of the Stackage backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = ["1.20.10"]
        obs = backend.StackageBackend.get_ordered_versions(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.StackageBackend.get_version, project
        )

    def test_is_url_valid(self):
        """Test the is_url_valid function of the Stackage backend."""
        self.assertTrue(
            backend.StackageBackend.is_url_valid(
                "https://www.stackage.org/package/conduit/"
            )
        )
        self.assertTrue(
            backend.StackageBackend.is_url_valid(
                "http://www.stackage.org/package/conduit/"
            )
        )
        self.assertTrue(
            backend.StackageBackend.is_url_valid("https://stackage.org/package/conduit")
        )
        self.assertTrue(
            backend.StackageBackend.is_url_valid(
                "https://www.stackage.org/package/cabal-install"
            )
        )
        self.assertTrue(
            backend.StackageBackend.is_url_valid("stackage.org/package/conduit")
        )
        self.assertFalse(backend.StackageBackend.is_url_valid("https://example.com"))
        self.assertFalse(
            backend.StackageBackend.is_url_valid(
                "https://evil-stackage.org/package/conduit"
            )
        )
        self.assertFalse(
            backend.StackageBackend.is_url_valid(
                "https://not-stackage.org/package/conduit"
            )
        )
        self.assertFalse(
            backend.StackageBackend.is_url_valid(
                "https://www.stackage.org.attacker.com/package/conduit"
            )
        )

    def test_parse_url(self):
        """Test the parse_url function of the Stackage backend."""
        cases = [
            ("https://www.stackage.org/package/conduit", "conduit"),
            ("https://www.stackage.org/package/conduit/", "conduit"),
            ("http://www.stackage.org/package/conduit", "conduit"),
            ("https://stackage.org/package/conduit", "conduit"),
            ("stackage.org/package/conduit", "conduit"),
            ("https://www.stackage.org/conduit", "conduit"),
            ("https://www.stackage.org/package/conduit/docs", "conduit"),
            ("https://www.stackage.org/package/conduit-1.3.5", "conduit"),
            (
                "https://www.stackage.org/package/conduit?snapshots=nightly",
                "conduit",
            ),
            ("https://www.stackage.org/package/conduit#readme", "conduit"),
            ("https://www.stackage.org/lts-22.14/package/conduit", "conduit"),
            (
                "https://www.stackage.org/nightly/package/cabal-install",
                "cabal-install",
            ),
            ("https://www.stackage.org/other/conduit", "conduit"),
        ]
        for url, exp_name in cases:
            with self.subTest(url=url):
                output = backend.StackageBackend.parse_url(url)
                exp = {
                    "name": exp_name,
                    "homepage": f"https://www.stackage.org/package/{exp_name}",
                    "backend": "Stackage",
                    "version_url": f"https://www.stackage.org/package/{exp_name}",
                    "version_scheme": "RPM",
                }
                self.assertEqual(output, exp)

    def test_parse_url_directory_prefill(self):
        """Test that partial or directory Stackage URLs pre-fill safely without crashing."""
        directory_urls = [
            "https://www.stackage.org",
            "https://www.stackage.org/",
            "https://www.stackage.org/package",
            "https://www.stackage.org/package/",
            "stackage.org",
        ]
        for url in directory_urls:
            with self.subTest(url=url):
                output = backend.StackageBackend.parse_url(url)
                exp = {
                    "name": "",
                    "homepage": "https://www.stackage.org/",
                    "backend": "Stackage",
                    "version_url": "https://www.stackage.org/",
                    "version_scheme": "RPM",
                }
                self.assertEqual(output, exp)

    @mock.patch(
        "anitya.lib.backends.BaseBackend.call_url",
        return_value=(
            '<a href="https://hackage.haskell.org/package/foo+bar">'
            '<span class="version">1.2.3</span></a>'
        ),
    )
    def test_get_versions_escapes_project_name(self, mock_call_url):
        """Assert regex metacharacters in project.name are escaped."""
        project = models.Project(
            name="foo+bar",
            homepage="https://www.stackage.org/package/foo+bar",
            backend=BACKEND,
        )
        self.assertEqual(backend.StackageBackend.get_versions(project), ["1.2.3"])


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(StackageBackendtests)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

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
anitya tests for the Launchpad backend.
"""

import unittest

import anitya.lib.backends.launchpad as backend
from anitya.db import models
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "Launchpad"


class LaunchpadBackendtests(DatabaseTestCase):
    """Launchpad backend tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        create_distro(self.session)
        self.create_project()

    def create_project(self):
        """Create some basic projects to work with."""
        project = models.Project(
            name="exaile", homepage="https://launchpad.net/exaile", backend=BACKEND
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="foo", homepage="https://launchpad.net/foo", backend=BACKEND
        )
        self.session.add(project)
        self.session.commit()

    def test_get_version(self):
        """Test the get_version function of the custom backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = "3.4.0"
        obs = backend.LaunchpadBackend.get_version(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.LaunchpadBackend.get_version, project
        )

    def test_get_version_url(self):
        """Assert that correct url is returned."""
        project = models.Project(
            name="test", homepage="http://example.org", backend=BACKEND
        )
        exp = "https://launchpad.net/test/+download"

        obs = backend.LaunchpadBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_with_version_url(self):
        """Assert version_url is used when project name differs from Launchpad slug."""
        cases = [
            "https://launchpad.net/elementaryicons",
            "https://launchpad.net/elementaryicons/",
            "https://launchpad.net/elementaryicons/+download",
            "launchpad.net/elementaryicons",
            "elementaryicons",
        ]
        for version_url in cases:
            with self.subTest(version_url=version_url):
                project = models.Project(
                    name="elementary-icon-theme",
                    homepage="https://launchpad.net/elementaryicons",
                    version_url=version_url,
                    backend=BACKEND,
                )
                self.assertEqual(
                    backend.LaunchpadBackend.get_version_url(project),
                    "https://launchpad.net/elementaryicons/+download",
                )

    def test_get_versions(self):
        """Test the get_versions function of the custom backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = [
            "3.3.0",
            "3.3.0-rc1",
            "3.3.0-rc2",
            "3.3.1",
            "3.3.2",
            "3.4.0",
            "3.4.0-beta2",
            "3.4.0-beta3",
            "3.4.0-rc0",
        ]
        obs = backend.LaunchpadBackend.get_ordered_versions(project)
        self.assertEqual(sorted(obs), exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.LaunchpadBackend.get_version, project
        )

    def test_is_url_valid(self):
        """Test the is_url_valid function of the Launchpad backend."""
        self.assertTrue(
            backend.LaunchpadBackend.is_url_valid("https://launchpad.net/terminator/")
        )
        self.assertTrue(
            backend.LaunchpadBackend.is_url_valid("http://launchpad.net/terminator/")
        )
        self.assertTrue(
            backend.LaunchpadBackend.is_url_valid(
                "https://www.launchpad.net/terminator/"
            )
        )
        self.assertTrue(
            backend.LaunchpadBackend.is_url_valid(
                "http://www.launchpad.net/terminator/"
            )
        )
        self.assertTrue(
            backend.LaunchpadBackend.is_url_valid("https://launchpad.net/exaile")
        )
        self.assertTrue(
            backend.LaunchpadBackend.is_url_valid("launchpad.net/terminator/")
        )
        self.assertFalse(backend.LaunchpadBackend.is_url_valid("https://example.com"))
        self.assertFalse(
            backend.LaunchpadBackend.is_url_valid(
                "https://evil-launchpad.net/terminator"
            )
        )
        self.assertFalse(
            backend.LaunchpadBackend.is_url_valid(
                "https://launchpad.net.attacker.com/terminator"
            )
        )

    def test_parse_url(self):
        """Test the parse_url function of the Launchpad backend."""
        cases = [
            ("https://launchpad.net/terminator/", "terminator"),
            ("https://launchpad.net/terminator", "terminator"),
            ("http://launchpad.net/terminator/", "terminator"),
            ("https://www.launchpad.net/terminator/", "terminator"),
            ("http://www.launchpad.net/terminator/", "terminator"),
            ("launchpad.net/terminator/", "terminator"),
            ("https://launchpad.net/terminator/+download", "terminator"),
            ("https://launchpad.net/terminator/+milestones", "terminator"),
            ("https://launchpad.net/terminator/+announcements", "terminator"),
            ("https://launchpad.net/terminator/+series", "terminator"),
            (
                "https://launchpad.net/terminator?tab=overview",
                "terminator",
            ),
            ("https://launchpad.net/terminator#readme", "terminator"),
        ]
        for url, exp_name in cases:
            with self.subTest(url=url):
                output = backend.LaunchpadBackend.parse_url(url)
                exp = {
                    "name": exp_name,
                    "homepage": f"https://launchpad.net/{exp_name}/",
                    "backend": "Launchpad",
                    "version_url": f"https://launchpad.net/{exp_name}/",
                    "version_scheme": "RPM",
                }
                self.assertEqual(output, exp)

    def test_parse_url_directory_prefill(self):
        """Test that partial or system Launchpad URLs pre-fill safely without crashing."""
        directory_urls = [
            "https://launchpad.net",
            "https://launchpad.net/",
            "https://launchpad.net/+tour",
            "https://launchpad.net/+login",
            "launchpad.net",
        ]
        for url in directory_urls:
            with self.subTest(url=url):
                exp = {
                    "name": "",
                    "homepage": "https://launchpad.net/",
                    "backend": "Launchpad",
                    "version_url": "https://launchpad.net/",
                    "version_scheme": "RPM",
                }
                self.assertEqual(backend.LaunchpadBackend.parse_url(url), exp)


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(LaunchpadBackendtests)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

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

import anitya.lib.backends.freshmeat as backend
from anitya.db import models
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "Freshmeat"


class FreshmeatBackendtests(DatabaseTestCase):
    """Drupal backend tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        create_distro(self.session)
        self.create_project()

    def create_project(self):
        """Create some basic projects to work with."""
        project = models.Project(
            name="atmail",
            homepage="http://freecode.com/projects/atmail",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="foo", homepage="http://freecode.com/projects/foo", backend=BACKEND
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="awstats",
            homepage="http://freecode.com/projects/awstats",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

    def test_get_version(self):
        """Test the get_version function of the freshmeat backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = "7"
        obs = backend.FreshmeatBackend.get_version(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.FreshmeatBackend.get_version, project
        )

        pid = 3
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.FreshmeatBackend.get_version, project
        )

    def test_get_version_url(self):
        """Assert that correct url is returned."""
        project = models.Project(
            name="test", homepage="http://example.org", backend=BACKEND
        )
        exp = "http://freshmeat.net/projects/test"

        obs = backend.FreshmeatBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_versions(self):
        """Test the get_versions function of the debian backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = ["6.3.5", "6.5.0", "6.6.0", "6.30.3", "7"]
        obs = backend.FreshmeatBackend.get_ordered_versions(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.FreshmeatBackend.get_versions, project
        )

        pid = 3
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.FreshmeatBackend.get_versions, project
        )

    def test_is_url_valid(self):
        """Test the is_url_valid function of the freshmeat backend."""
        valid_urls = [
            "https://freecode.com/projects/atmail",
            "http://freecode.com/projects/atmail",
            "https://www.freecode.com/projects/atmail",
            "freecode.com/projects/atmail",
            "http://freshmeat.net/projects/atmail",
            "https://freshmeat.net/projects/atmail",
            "https://www.freshmeat.net/projects/atmail",
        ]
        for url in valid_urls:
            with self.subTest(url=url):
                self.assertTrue(backend.FreshmeatBackend.is_url_valid(url))

        invalid_urls = [
            "",
            "https://example.com",
            "https://freecode.com.attacker.com/projects/atmail",
            "https://freecode.com@attacker.com/projects/atmail",
            "ftp://freecode.com/projects/atmail",
        ]
        for url in invalid_urls:
            with self.subTest(url=url):
                self.assertFalse(backend.FreshmeatBackend.is_url_valid(url))

    def test_parse_url(self):
        """Test the parse_url function of the freshmeat backend."""
        cases = [
            (
                "https://freecode.com/projects/atmail",
                "atmail",
                "https://freecode.com/projects/atmail",
            ),
            (
                "http://freecode.com/projects/atmail/releases/1234",
                "atmail",
                "http://freecode.com/projects/atmail",
            ),
            (
                "https://www.freecode.com/projects/awstats?tab=releases#top",
                "awstats",
                "https://www.freecode.com/projects/awstats",
            ),
            (
                "freecode.com/projects/atmail",
                "atmail",
                "https://freecode.com/projects/atmail",
            ),
            (
                "http://freshmeat.net/projects/atmail/",
                "atmail",
                "http://freshmeat.net/projects/atmail",
            ),
        ]
        for url, exp_name, exp_homepage in cases:
            with self.subTest(url=url):
                exp = {
                    "name": exp_name,
                    "homepage": exp_homepage,
                    "backend": "Freshmeat",
                    "version_url": "",
                    "version_scheme": "RPM",
                }
                self.assertEqual(backend.FreshmeatBackend.parse_url(url), exp)

    def test_parse_url_directory_prefill(self):
        """Test that parse_url safely pre-fills empty fields for incomplete URLs."""
        cases = {
            "": "https://freecode.com/",
            "https://freecode.com/": "https://freecode.com/",
            "https://freecode.com/projects/": "https://freecode.com/",
            "freecode.com": "https://freecode.com/",
            "http://freshmeat.net/about": "http://freshmeat.net/",
        }
        for url, exp_homepage in cases.items():
            with self.subTest(url=url):
                exp = {
                    "name": "",
                    "homepage": exp_homepage,
                    "backend": "Freshmeat",
                    "version_url": "",
                    "version_scheme": "RPM",
                }
                self.assertEqual(backend.FreshmeatBackend.parse_url(url), exp)


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(FreshmeatBackendtests)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

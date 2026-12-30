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
anitya tests for the rubygems backend.
"""

import unittest

import mock

import anitya.lib.backends.rubygems as backend
from anitya.db import models
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "Rubygems"


class RubygemsBackendtests(DatabaseTestCase):
    """Rubygems backend tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        create_distro(self.session)
        self.create_project()

    def create_project(self):
        """Create some basic projects to work with."""
        project = models.Project(
            name="bio", homepage="https://rubygems.org/gems/bio", backend=BACKEND
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="biofoobar",
            homepage="https://rubygems.org/gems/biofoobar",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

    def test_get_version(self):
        """Test the get_version function of the rubygems backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = "1.5.1"
        obs = backend.RubygemsBackend.get_version(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.RubygemsBackend.get_version, project
        )

    def test_get_version_url(self):
        """
        Assert that correct url is returned.
        """
        project = models.Project(
            name="test", homepage="https://example.org", backend=BACKEND
        )
        exp = "https://rubygems.org/api/v1/versions/test/latest.json"

        obs = backend.RubygemsBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_versions(self):
        """Test the get_versions function of the rubygems backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = ["1.5.1"]
        obs = backend.RubygemsBackend.get_ordered_versions(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.RubygemsBackend.get_version, project
        )

    def test_rubygems_get_versions_not_modified(self):
        """Assert that not modified response is handled correctly"""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp_url = "https://rubygems.org/api/v1/versions/bio/latest.json"

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(status_code=304)
            versions = backend.RubygemsBackend.get_versions(project)

            m_call.assert_called_with(exp_url, last_change=None)
            self.assertEqual(versions, [])

    def test_rubygems_get_versions_http_error(self):
        """Assert that non-200 HTTP responses raise AnityaPluginException."""
        project = models.Project.get(self.session, 1)

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(status_code=404, reason="Not Found")
            with self.assertRaises(AnityaPluginException) as ctx:
                backend.RubygemsBackend.get_versions(project)
            self.assertIn("404", str(ctx.exception))

    def test_rubygems_check_feed(self):
        """Test the check_feed method of the rubygems backend."""
        generator = backend.RubygemsBackend.check_feed()
        items = list(generator)

        self.assertEqual(
            items[0],
            (
                "mathrix-rails",
                "https://rubygems.org/gems/mathrix-rails",
                "Rubygems",
                "1.0.0",
            ),
        )
        self.assertEqual(
            items[1],
            ("zipcoder", "https://rubygems.org/gems/zipcoder", "Rubygems", "0.2.0"),
        )
        # etc...

    @mock.patch("anitya.lib.backends.rubygems.RubygemsBackend.call_url")
    def test_rubygems_check_feed_http_error(self, mock_call):
        """Test check_feed raises AnityaPluginException on non-200 status code."""
        mock_resp = mock.Mock()
        mock_resp.status_code = 429
        mock_resp.reason = "Too Many Requests"
        mock_call.return_value = mock_resp

        with self.assertRaises(AnityaPluginException) as ctx:
            list(backend.RubygemsBackend.check_feed())
        self.assertIn("Failed to download", str(ctx.exception))
        self.assertIn("429", str(ctx.exception))

    @mock.patch("anitya.lib.backends.rubygems.RubygemsBackend.call_url")
    def test_rubygems_check_feed_non_list_response(self, mock_call):
        """Test check_feed handles non-list JSON responses gracefully without crashing."""
        mock_resp = mock.Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"error": "Too Many Requests"}
        mock_call.return_value = mock_resp

        items = list(backend.RubygemsBackend.check_feed())
        self.assertEqual(items, [])

    @mock.patch("anitya.lib.backends.rubygems.RubygemsBackend.call_url")
    def test_rubygems_check_feed_malformed_items(self, mock_call):
        """Test check_feed skips malformed or missing items gracefully."""
        mock_resp = mock.Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [
            "not_a_dict",
            {"name": "missing_version"},
            {"version": "1.0.0"},
            {"name": "", "version": "1.0.0"},
            {"name": "valid-gem", "version": "2.0.0"},
        ]
        mock_call.return_value = mock_resp

        items = list(backend.RubygemsBackend.check_feed())
        self.assertEqual(len(items), 1)
        self.assertEqual(
            items[0],
            ("valid-gem", "https://rubygems.org/gems/valid-gem", "Rubygems", "2.0.0"),
        )

    def test_is_url_valid(self):
        """Test the is_url_valid function of the Rubygems backend."""
        self.assertTrue(
            backend.RubygemsBackend.is_url_valid("https://rubygems.org/gems/aa/")
        )
        self.assertTrue(
            backend.RubygemsBackend.is_url_valid("http://rubygems.org/gems/aa/")
        )
        self.assertTrue(
            backend.RubygemsBackend.is_url_valid("https://www.rubygems.org/gems/aa/")
        )
        self.assertTrue(
            backend.RubygemsBackend.is_url_valid("http://www.rubygems.org/gems/aa/")
        )
        self.assertTrue(backend.RubygemsBackend.is_url_valid("rubygems.org/gems/aa/"))
        self.assertFalse(backend.RubygemsBackend.is_url_valid("https://example.com"))
        self.assertFalse(
            backend.RubygemsBackend.is_url_valid("https://notrubygems.org")
        )
        self.assertFalse(
            backend.RubygemsBackend.is_url_valid(
                "https://rubygems.org.attacker.com/gems/aa/"
            )
        )

    def test_parse_url(self):
        """Test the parse_url function of the rubygems backend."""
        cases = [
            ("https://rubygems.org/gems/rails", "rails"),
            ("https://rubygems.org/gems/rails/", "rails"),
            ("https://rubygems.org/gems/rails/versions", "rails"),
            ("https://rubygems.org/gems/rails/versions/7.1.3", "rails"),
            ("https://rubygems.org/gems/rails?param=val#readme", "rails"),
            ("http://rubygems.org/gems/rails", "rails"),
            ("https://www.rubygems.org/gems/rails", "rails"),
            ("http://www.rubygems.org/gems/rails", "rails"),
            ("rubygems.org/gems/rails", "rails"),
            ("https://rubygems.org/rails", "rails"),
        ]
        for url, exp_name in cases:
            with self.subTest(url=url):
                output = backend.RubygemsBackend.parse_url(url)
                exp = {
                    "name": exp_name,
                    "homepage": f"https://rubygems.org/gems/{exp_name}",
                    "backend": "Rubygems",
                    "version_url": f"https://rubygems.org/gems/{exp_name}",
                    "version_scheme": "Semantic",
                }
                self.assertEqual(output, exp)

    def test_parse_url_directory_prefill(self):
        """Test that partial or directory Rubygems URLs pre-fill safely without crashing."""
        directory_urls = [
            "https://rubygems.org",
            "https://rubygems.org/",
            "https://rubygems.org/gems",
            "https://rubygems.org/gems/",
            "rubygems.org",
            "https://rubygems.org/other/path",
        ]
        for url in directory_urls:
            with self.subTest(url=url):
                output = backend.RubygemsBackend.parse_url(url)
                exp = {
                    "name": "",
                    "homepage": "https://rubygems.org/",
                    "backend": "Rubygems",
                    "version_url": "https://rubygems.org/",
                    "version_scheme": "Semantic",
                }
                self.assertEqual(output, exp)

    def test_is_url_valid_whitespace_and_case(self):
        """Assert whitespace and uppercase schemes are handled in is_url_valid."""
        self.assertTrue(
            backend.RubygemsBackend.is_url_valid("  https://rubygems.org/gems/rails  ")
        )
        self.assertTrue(
            backend.RubygemsBackend.is_url_valid("HTTPS://rubygems.org/gems/rails")
        )
        self.assertFalse(backend.RubygemsBackend.is_url_valid(""))


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(RubygemsBackendtests)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

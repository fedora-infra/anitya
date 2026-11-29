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

import anitya.lib.backends.cpan as backend
from anitya.db import models
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "CPAN (perl)"


class CpanBackendtests(DatabaseTestCase):
    """custom backend tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        create_distro(self.session)
        self.create_project()

    def create_project(self):
        """Create some basic projects to work with."""
        project = models.Project(
            name="SOAP", homepage="https://metacpan.org/dist/SOAP/", backend=BACKEND
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="foo", homepage="https://metacpan.org/dist/foo/", backend=BACKEND
        )
        self.session.add(project)
        self.session.commit()

    def test_cpan_get_version(self):
        """Test the get_version function of the custom backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = "0.28"
        obs = backend.CpanBackend.get_version(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.CpanBackend.get_version, project
        )

    def test_get_version_url(self):
        """Assert that correct url is returned."""
        project = models.Project(
            name="test", homepage="http://example.org", backend=BACKEND
        )
        exp = "https://metacpan.org/dist/test/"

        obs = backend.CpanBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_cpan_get_versions(self):
        """Test the get_versions function of the custom backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = ["0.28"]
        obs = backend.CpanBackend.get_ordered_versions(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.CpanBackend.get_version, project
        )

    def test_is_url_valid(self):
        """Test the is_url_valid function of the cpan backend."""
        valid_urls = [
            "https://metacpan.org/dist/Net-Whois-Raw/",
            "http://metacpan.org/dist/Net-Whois-Raw/",
            "metacpan.org/dist/Net-Whois-Raw/",
            "https://cpan.org/dist/SOAP",
            "http://search.cpan.org/dist/Net-Whois-Raw/",
            "https://www.cpan.org/modules/by-module/Net/",
        ]
        for url in valid_urls:
            self.assertTrue(backend.CpanBackend.is_url_valid(url))

        invalid_urls = [
            "https://example.com",
            "http://example.com/metacpan.org",
        ]
        for url in invalid_urls:
            self.assertFalse(backend.CpanBackend.is_url_valid(url))

    def test_parse_url(self):
        """Test the parse_url function of the cpan backend."""
        exp = {
            "name": "Net-Whois-Raw",
            "homepage": "https://metacpan.org/dist/Net-Whois-Raw/",
            "backend": "CPAN (perl)",
            "version_url": "https://metacpan.org/dist/Net-Whois-Raw/",
            "version_scheme": "RPM",
        }

        urls = [
            "https://metacpan.org/dist/Net-Whois-Raw/",
            "https://metacpan.org/dist/Net-Whois-Raw",
            "http://metacpan.org/dist/Net-Whois-Raw",
            "metacpan.org/dist/Net-Whois-Raw",
            "https://metacpan.org/dist/Net-Whois-Raw?tab=releases#top",
            "https://metacpan.org/pod/Net::Whois::Raw",
            "https://metacpan.org/pod/Net-Whois-Raw",
            "https://metacpan.org/pod/distribution/Net-Whois-Raw/lib/Net/Whois/Raw.pm",
            "https://metacpan.org/release/AUTHOR/Net-Whois-Raw-1.23",
            "https://metacpan.org/release/AUTHOR/Net-Whois-Raw-0.38_06/",
            "https://metacpan.org/release/Net-Whois-Raw",
            "http://search.cpan.org/dist/Net-Whois-Raw/",
            "https://cpan.org/modules/by-module/Net/Net-Whois-Raw-1.23.tar.gz",
        ]
        for url in urls:
            self.assertEqual(backend.CpanBackend.parse_url(url), exp)

        # Test another package
        exp_soap = {
            "name": "SOAP",
            "homepage": "https://metacpan.org/dist/SOAP/",
            "backend": "CPAN (perl)",
            "version_url": "https://metacpan.org/dist/SOAP/",
            "version_scheme": "RPM",
        }
        self.assertEqual(
            backend.CpanBackend.parse_url("https://cpan.org/dist/SOAP"),
            exp_soap,
        )

        # Test incomplete and non-CPAN URLs pre-fill without raising exceptions
        partial_cases = [
            (
                "https://metacpan.org/",
                {
                    "name": "",
                    "homepage": "https://metacpan.org",
                    "backend": "CPAN (perl)",
                    "version_url": "https://metacpan.org",
                    "version_scheme": "RPM",
                },
            ),
            (
                "https://metacpan.org/dist/",
                {
                    "name": "",
                    "homepage": "https://metacpan.org/dist",
                    "backend": "CPAN (perl)",
                    "version_url": "https://metacpan.org/dist",
                    "version_scheme": "RPM",
                },
            ),
            (
                "metacpan.org",
                {
                    "name": "",
                    "homepage": "https://metacpan.org",
                    "backend": "CPAN (perl)",
                    "version_url": "https://metacpan.org",
                    "version_scheme": "RPM",
                },
            ),
            (
                "https://example.com/foo/bar",
                {
                    "name": "bar",
                    "homepage": "https://example.com/foo/bar",
                    "backend": "CPAN (perl)",
                    "version_url": "https://example.com/foo/bar",
                    "version_scheme": "RPM",
                },
            ),
            (
                "",
                {
                    "name": "",
                    "homepage": "",
                    "backend": "CPAN (perl)",
                    "version_url": "",
                    "version_scheme": "RPM",
                },
            ),
        ]
        for url, expected in partial_cases:
            self.assertEqual(backend.CpanBackend.parse_url(url), expected)

    def test_cpan_check_feed(self):
        """Test the check_feed method of the cpan backend."""
        generator = backend.CpanBackend.check_feed()
        items = list(generator)

        self.assertEqual(
            items[0],
            (
                "URI-Fast",
                "https://metacpan.org/dist/URI-Fast/",
                "CPAN (perl)",
                "0.38_06",
            ),
        )
        self.assertEqual(
            items[1],
            (
                "Model-Envoy",
                "https://metacpan.org/dist/Model-Envoy/",
                "CPAN (perl)",
                "0.2.4",
            ),
        )
        # etc...

    @mock.patch("anitya.lib.backends.cpan.CpanBackend.call_url")
    def test_cpan_check_feed_invalid_title(self, mock_call):
        """Test check_feed handles unparseable titles gracefully without crashing."""
        xml = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"'
            ' xmlns="http://purl.org/rss/1.0/">'
            "<channel><title>CPAN</title></channel>"
            "<item><title>InvalidTitleWithoutHyphen</title></item>"
            "<item><title>Foo-Bar-1.2.3</title></item>"
            "<item><title></title></item>"
            "</rdf:RDF>"
        )
        mock_resp = mock.Mock()
        mock_resp.text = xml
        mock_call.return_value = mock_resp

        items = list(backend.CpanBackend.check_feed())
        self.assertEqual(len(items), 1)
        self.assertEqual(
            items[0],
            (
                "Foo-Bar",
                "https://metacpan.org/dist/Foo-Bar/",
                "CPAN (perl)",
                "1.2.3",
            ),
        )


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(CpanBackendtests)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

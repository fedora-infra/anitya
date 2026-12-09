# -*- coding: utf-8 -*-
#
# Copyright © 2014-2019  Red Hat, Inc.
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
anitya tests for the packagist backend.
"""

import unittest

import mock

import anitya.lib.backends.packagist as backend
from anitya.db import models
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "Packagist"


class PackagistBackendtests(DatabaseTestCase):
    """Packagist backend tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        create_distro(self.session)
        self.create_project()

    def create_project(self):
        """Create some basic projects to work with."""
        project = models.Project(
            name="php-code-coverage",
            homepage="https://packagist.org/packages/phpunit/php-code-coverage",
            version_url="phpunit",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="fake",
            homepage="https://packagist.org/packages/fake/php-fake",
            version_url="fake",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        project = models.Project(
            name="php-timer",
            homepage="https://packagist.org/packages/phpunit/php-timer",
            version_url="phpunit",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

    def test_packagist_get_version(self):
        """Test the get_version function of the packagist backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = "2.0.17"
        obs = backend.PackagistBackend.get_version(project)
        self.assertEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.PackagistBackend.get_version, project
        )

        pid = 3
        project = models.Project.get(self.session, pid)
        exp = "1.0.5"
        obs = backend.PackagistBackend.get_version(project)
        self.assertEqual(obs, exp)

    def test_get_version_url(self):
        """
        Assert that correct url is returned.
        """
        project = models.Project(
            name="test",
            homepage="https://example.org",
            version_url="test",
            backend=BACKEND,
        )
        exp = "https://packagist.org/packages/test/test.json"

        obs = backend.PackagistBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_missing_version_url(self):
        """
        Assert that correct url is returned when project
        version url is missing.
        """
        project = models.Project(
            name="test", homepage="https://example.org", backend=BACKEND
        )
        exp = ""

        obs = backend.PackagistBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_from_homepage(self):
        """Assert that vendor is extracted from homepage when version_url is missing."""
        project = models.Project(
            name="php-code-coverage",
            homepage="https://packagist.org/packages/phpunit/php-code-coverage",
            backend=BACKEND,
        )
        exp = "https://packagist.org/packages/phpunit/php-code-coverage.json"

        obs = backend.PackagistBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_with_full_url(self):
        """Assert that vendor is extracted when version_url is a full or schemeless URL."""
        project = models.Project(
            name="php-code-coverage",
            version_url="https://packagist.org/packages/phpunit/php-code-coverage",
            backend=BACKEND,
        )
        exp = "https://packagist.org/packages/phpunit/php-code-coverage.json"

        obs = backend.PackagistBackend.get_version_url(project)
        self.assertEqual(obs, exp)

        project.version_url = (
            "Packagist.org/packages/phpunit/php-code-coverage?tab=readme#versions"
        )
        self.assertEqual(backend.PackagistBackend.get_version_url(project), exp)

        project.version_url = (
            "https://www.packagist.org/packages/phpunit/php-code-coverage"
        )
        self.assertEqual(backend.PackagistBackend.get_version_url(project), exp)

        project.version_url = "https://example.com/foo/bar"
        self.assertEqual(backend.PackagistBackend.get_version_url(project), "")

    def test_packagist_get_versions(self):
        """Test the get_versions function of the packagist backend."""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp = [
            "1.2.0",
            "1.2.1",
            "1.2.10",
            "1.2.11",
            "1.2.12",
            "1.2.13",
            "1.2.14",
            "1.2.15",
            "1.2.16",
            "1.2.17",
            "1.2.18",
            "1.2.2",
            "1.2.3",
            "1.2.6",
            "1.2.7",
            "1.2.8",
            "1.2.9",
            "1.2.x-dev",
            "2.0.0",
            "2.0.1",
            "2.0.10",
            "2.0.11",
            "2.0.12",
            "2.0.13",
            "2.0.14",
            "2.0.15",
            "2.0.16",
            "2.0.17",
            "2.0.2",
            "2.0.3",
            "2.0.4",
            "2.0.5",
            "2.0.6",
            "2.0.7",
            "2.0.8",
            "2.0.9",
            "2.0.x-dev",
            "dev-feature/path-coverage",
            "dev-master",
        ]
        obs = backend.PackagistBackend.get_versions(project)
        self.assertListEqual(obs, exp)

        pid = 2
        project = models.Project.get(self.session, pid)
        self.assertRaises(
            AnityaPluginException, backend.PackagistBackend.get_versions, project
        )

        pid = 3
        project = models.Project.get(self.session, pid)
        exp = ["dev-master", "1.0.3", "1.0.4", "1.0.5"]
        obs = backend.PackagistBackend.get_ordered_versions(project)
        self.assertEqual(obs, exp)

    def test_packagist_get_versions_missing_version_url(self):
        """
        Assert that exception is raised when project version url is missing.
        """
        project = models.Project(
            name="test", homepage="https://example.org", backend=BACKEND
        )

        self.assertRaises(
            AnityaPluginException, backend.PackagistBackend.get_versions, project
        )

    def test_packagist_get_versions_not_modified(self):
        """Assert that not modified response is handled correctly"""
        pid = 1
        project = models.Project.get(self.session, pid)
        exp_url = "https://packagist.org/packages/phpunit/php-code-coverage.json"

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(status_code=304)
            versions = backend.PackagistBackend.get_versions(project)

            m_call.assert_called_with(exp_url, last_change=None)
            self.assertEqual(versions, [])

    def test_packagist_get_versions_http_error(self):
        """Assert that non-200 HTTP responses raise AnityaPluginException."""
        project = models.Project.get(self.session, 1)

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(status_code=502, reason="Bad Gateway")
            with self.assertRaises(AnityaPluginException) as ctx:
                backend.PackagistBackend.get_versions(project)
            self.assertIn("502", str(ctx.exception))

    def test_is_url_valid(self):
        """Test the is_url_valid function of the Packagist backend."""
        valid_urls = [
            "https://packagist.org/packages/phpunit/php-code-coverage",
            "http://packagist.org/packages/phpunit/php-code-coverage",
            "packagist.org/packages/phpunit/php-code-coverage",
            "https://www.packagist.org/packages/phpunit/php-code-coverage",
            "  HTTPS://Packagist.org/packages/phpunit/php-code-coverage  ",
        ]
        for url in valid_urls:
            self.assertTrue(backend.PackagistBackend.is_url_valid(url))

        invalid_urls = [
            "",
            "   ",
            "https://example.com",
            "https://github.com/foo/bar",
            "ftp://packagist.org/packages/phpunit/php-code-coverage",
            "https://evil-packagist.org/packages/phpunit/php-code-coverage",
            "https://packagist.org.attacker.com/packages/phpunit/php-code-coverage",
            "https://example.com/?q=packagist.org",
        ]
        for url in invalid_urls:
            self.assertFalse(backend.PackagistBackend.is_url_valid(url))

    def test_parse_url(self):
        """Test the parse_url function of the Packagist backend."""
        exp = {
            "name": "php-code-coverage",
            "homepage": "https://packagist.org/packages/phpunit/php-code-coverage",
            "backend": "Packagist",
            "version_url": "phpunit",
            "version_scheme": "RPM",
        }
        urls = [
            "https://packagist.org/packages/phpunit/php-code-coverage",
            "https://packagist.org/packages/phpunit/php-code-coverage/",
            "http://packagist.org/packages/phpunit/php-code-coverage",
            "packagist.org/packages/phpunit/php-code-coverage",
            "  https://packagist.org/packages/phpunit/php-code-coverage  ",
            "https://packagist.org/packages/phpunit/php-code-coverage.json",
            "https://packagist.org/packages/phpunit/php-code-coverage.git",
            "https://packagist.org/packages/phpunit/php-code-coverage/stats",
            "https://packagist.org/packages/phpunit/php-code-coverage/dependents",
            "https://packagist.org/packages/phpunit/php-code-coverage?tab=readme#versions",
            "https://packagist.org/phpunit/php-code-coverage",
        ]
        for url in urls:
            self.assertEqual(backend.PackagistBackend.parse_url(url), exp)

        self.assertEqual(
            backend.PackagistBackend.parse_url(
                "https://packagist.org/packages/packages/my-pkg"
            ),
            {
                "name": "my-pkg",
                "homepage": "https://packagist.org/packages/packages/my-pkg",
                "backend": "Packagist",
                "version_url": "packages",
                "version_scheme": "RPM",
            },
        )

    def test_parse_url_directory_prefill(self):
        """Test that root or incomplete Packagist URLs pre-fill safely without crashing."""
        directory_urls = [
            "",
            "https://packagist.org",
            "https://packagist.org/",
            "https://packagist.org/packages",
            "https://packagist.org/packages/",
            "https://packagist.org/packages/phpunit",
            "packagist.org",
        ]
        for url in directory_urls:
            with self.subTest(url=url):
                exp = {
                    "name": "",
                    "homepage": "https://packagist.org/",
                    "backend": "Packagist",
                    "version_url": "",
                    "version_scheme": "RPM",
                }
                self.assertEqual(backend.PackagistBackend.parse_url(url), exp)

    def test_parse_url_preserves_package_names_matching_subpaths(self):
        """Assert route names are not removed when they are package names."""
        subpath_names = (
            "stats",
            "dependents",
            "suggesters",
            "security-advisories",
            "abandonments",
        )
        for name in subpath_names:
            with self.subTest(name=name):
                self.assertEqual(
                    backend.PackagistBackend.parse_url(
                        f"https://packagist.org/packages/acme/{name}"
                    ),
                    {
                        "name": name,
                        "homepage": f"https://packagist.org/packages/acme/{name}",
                        "backend": "Packagist",
                        "version_url": "acme",
                        "version_scheme": "RPM",
                    },
                )

    def test_check_duplicate(self):
        """Test the check_duplicate method of Packagist backend."""
        dup = models.Project(
            name="php-code-coverage",
            version_url="phpunit",
            backend=BACKEND,
        )
        found = backend.PackagistBackend.check_duplicate(self.session, dup)
        self.assertIsNotNone(found)
        self.assertEqual(found.name, "php-code-coverage")

        # Missing name or version_url
        self.assertIsNone(
            backend.PackagistBackend.check_duplicate(
                self.session, models.Project(name="", backend=BACKEND)
            )
        )
        self.assertIsNone(
            backend.PackagistBackend.check_duplicate(
                self.session,
                models.Project(name="foo", version_url=None, backend=BACKEND),
            )
        )

        # Non-matching
        non_dup = models.Project(
            name="non-existent",
            version_url="phpunit",
            backend=BACKEND,
        )
        self.assertIsNone(
            backend.PackagistBackend.check_duplicate(self.session, non_dup)
        )


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(PackagistBackendtests)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

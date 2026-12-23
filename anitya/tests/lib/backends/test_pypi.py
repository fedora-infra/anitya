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
anitya tests for the pypi backend.
"""

import mock

import anitya.lib.backends.pypi as backend
from anitya.db import models
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "PyPI"


class PypiBackendtests(DatabaseTestCase):
    """pypi backend tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        create_distro(self.session)

    def test_get_version_missing_project(self):
        """Assert an AnityaPluginException is raised for projects that result in 404."""
        project = models.Project(
            name="repo_manager_fake",
            homepage="https://pypi.org/project/repo_manager_fake/",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()

        self.assertRaises(
            AnityaPluginException, backend.PypiBackend.get_version, project
        )

    def test_pypi_get_version(self):
        """Test the get_version function of the pypi backend."""
        project = models.Project(
            name="chai", homepage="https://pypi.org/project/chai/", backend=BACKEND
        )
        self.session.add(project)
        self.session.commit()

        obs = backend.PypiBackend.get_version(project)
        self.assertEqual(obs, "1.1.2")

    def test_pypi_get_version_not_modified(self):
        """Assert that not modified response is handled correctly"""
        project = models.Project(
            name="repo_manager",
            homepage="https://pypi.org/project/repo_manager/",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()
        exp_url = "https://pypi.org/pypi/repo_manager/json"

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(status_code=304)
            versions = backend.PypiBackend.get_version(project)

            m_call.assert_called_with(exp_url, last_change=None)
            self.assertEqual(versions, None)

    def test_get_version_url(self):
        """
        Assert that correct url is returned.
        """
        project = models.Project(
            name="test", homepage="https://example.org", backend=BACKEND
        )
        exp = "https://pypi.org/pypi/test/json"

        obs = backend.PypiBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_pypi_get_versions(self):
        """Test the get_versions function of the pypi backend."""
        project = models.Project(
            name="repo_manager",
            homepage="https://pypi.org/project/repo_manager/",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()
        exp = ["0.1.0"]

        obs = backend.PypiBackend.get_versions(project)
        self.assertEqual(obs, exp)

    def test_pypi_get_versions_yanked(self):
        """Test the get_versions function filters out yanked versions."""
        project = models.Project(
            name="nltk",
            homepage="https://pypi.org/project/nltk/",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()
        exp = ["3.7"]

        obs = backend.PypiBackend.get_versions(project)
        self.assertEqual(obs, exp)

    def test_pypi_get_versions_no_releases(self):
        """Assert that JSON response with no releases is handled correctly"""
        project = models.Project(
            name="repo_manager",
            homepage="https://pypi.org/project/repo_manager/",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()
        exp_url = "https://pypi.org/pypi/repo_manager/json"

        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {}

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock_response
            versions = backend.PypiBackend.get_versions(project)

            m_call.assert_called_with(exp_url, last_change=None)
            self.assertEqual(versions, [])

    def test_pypi_get_versions_not_modified(self):
        """Assert that not modified response is handled correctly"""
        project = models.Project(
            name="repo_manager",
            homepage="https://pypi.org/project/repo_manager/",
            backend=BACKEND,
        )
        self.session.add(project)
        self.session.commit()
        exp_url = "https://pypi.org/pypi/repo_manager/json"

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(status_code=304)
            versions = backend.PypiBackend.get_versions(project)

            m_call.assert_called_with(exp_url, last_change=None)
            self.assertEqual(versions, [])

    def test_is_url_valid(self):
        """Test the is_url_valid function of the PyPi backend."""
        self.assertTrue(
            backend.PypiBackend.is_url_valid("https://pypi.org/project/fedmsg/")
        )
        self.assertTrue(
            backend.PypiBackend.is_url_valid("http://pypi.org/project/fedmsg/")
        )
        self.assertTrue(
            backend.PypiBackend.is_url_valid("https://www.pypi.org/project/fedmsg/")
        )
        self.assertTrue(
            backend.PypiBackend.is_url_valid("http://www.pypi.org/project/fedmsg/")
        )
        self.assertTrue(
            backend.PypiBackend.is_url_valid("https://pypi.python.org/pypi/fedmsg/")
        )
        self.assertTrue(
            backend.PypiBackend.is_url_valid("http://pypi.python.org/pypi/fedmsg/")
        )
        self.assertTrue(backend.PypiBackend.is_url_valid("pypi.org/project/fedmsg/"))
        self.assertFalse(backend.PypiBackend.is_url_valid("https://example.com"))
        self.assertFalse(backend.PypiBackend.is_url_valid("https://notpypi.org"))
        self.assertFalse(
            backend.PypiBackend.is_url_valid(
                "https://pypi.org.attacker.com/project/fedmsg/"
            )
        )

    def test_parse_url(self):
        """Test the parse_url function of the PyPi backend."""
        output = backend.PypiBackend.parse_url("https://pypi.org/project/fedmsg/")
        exp = {
            "name": "fedmsg",
            "homepage": "https://pypi.org/project/fedmsg/",
            "backend": "PyPI",
            "version_url": "https://pypi.org/project/fedmsg/",
            "version_scheme": "Python (PEP 440)",
        }
        self.assertEqual(output, exp)

    def test_parse_url_variations(self):
        """Test parse_url with various valid PyPI URL formats."""
        test_cases = [
            (
                "https://pypi.org/project/requests",
                {
                    "name": "requests",
                    "homepage": "https://pypi.org/project/requests/",
                    "backend": "PyPI",
                    "version_url": "https://pypi.org/project/requests/",
                    "version_scheme": "Python (PEP 440)",
                },
            ),
            (
                "http://pypi.org/project/requests/",
                {
                    "name": "requests",
                    "homepage": "https://pypi.org/project/requests/",
                    "backend": "PyPI",
                    "version_url": "https://pypi.org/project/requests/",
                    "version_scheme": "Python (PEP 440)",
                },
            ),
            (
                "https://pypi.org/project/requests/2.28.1/",
                {
                    "name": "requests",
                    "homepage": "https://pypi.org/project/requests/",
                    "backend": "PyPI",
                    "version_url": "https://pypi.org/project/requests/",
                    "version_scheme": "Python (PEP 440)",
                },
            ),
            (
                "https://pypi.org/project/requests/#files",
                {
                    "name": "requests",
                    "homepage": "https://pypi.org/project/requests/",
                    "backend": "PyPI",
                    "version_url": "https://pypi.org/project/requests/",
                    "version_scheme": "Python (PEP 440)",
                },
            ),
            (
                "https://pypi.org/project/requests/?utm_source=feed",
                {
                    "name": "requests",
                    "homepage": "https://pypi.org/project/requests/",
                    "backend": "PyPI",
                    "version_url": "https://pypi.org/project/requests/",
                    "version_scheme": "Python (PEP 440)",
                },
            ),
            (
                "https://pypi.python.org/pypi/requests/",
                {
                    "name": "requests",
                    "homepage": "https://pypi.org/project/requests/",
                    "backend": "PyPI",
                    "version_url": "https://pypi.org/project/requests/",
                    "version_scheme": "Python (PEP 440)",
                },
            ),
            (
                "https://pypi.python.org/pypi/requests/2.28.1",
                {
                    "name": "requests",
                    "homepage": "https://pypi.org/project/requests/",
                    "backend": "PyPI",
                    "version_url": "https://pypi.org/project/requests/",
                    "version_scheme": "Python (PEP 440)",
                },
            ),
            (
                "https://pypi.org/requests",
                {
                    "name": "requests",
                    "homepage": "https://pypi.org/project/requests/",
                    "backend": "PyPI",
                    "version_url": "https://pypi.org/project/requests/",
                    "version_scheme": "Python (PEP 440)",
                },
            ),
            (
                "pypi.org/project/requests/",
                {
                    "name": "requests",
                    "homepage": "https://pypi.org/project/requests/",
                    "backend": "PyPI",
                    "version_url": "https://pypi.org/project/requests/",
                    "version_scheme": "Python (PEP 440)",
                },
            ),
        ]
        for url, expected in test_cases:
            with self.subTest(url=url):
                self.assertEqual(backend.PypiBackend.parse_url(url), expected)

    def test_parse_url_directory_prefill(self):
        """Test that partial or directory PyPI URLs pre-fill safely without crashing."""
        directory_urls = [
            "https://pypi.org",
            "https://pypi.org/",
            "https://pypi.org/project/",
            "https://pypi.org/project",
            "https://pypi.org/pypi/",
            "pypi.org",
            "https://pypi.org/other/path",
        ]
        for url in directory_urls:
            with self.subTest(url=url):
                exp = {
                    "name": "",
                    "homepage": "https://pypi.org/",
                    "backend": "PyPI",
                    "version_url": "https://pypi.org/",
                    "version_scheme": "Python (PEP 440)",
                }
                self.assertEqual(backend.PypiBackend.parse_url(url), exp)

    def test_pypi_check_feed(self):
        """Test the check_feed method of the pypi backend."""
        generator = backend.PypiBackend.check_feed()
        items = list(generator)

        self.assertEqual(
            items[0],
            ("simplemdx", "https://pypi.org/project/simplemdx/", "PyPI", "0.1.2"),
        )
        self.assertEqual(
            items[1],
            (
                "tapioca-trustwave-appscanner",
                "https://pypi.org/project/tapioca-trustwave-appscanner/",
                "PyPI",
                "0.3",
            ),
        )

    @mock.patch("anitya.lib.backends.pypi.PypiBackend.call_url")
    def test_pypi_check_feed_single_item(self, mock_call):
        """Test check_feed handles single-item feed without TypeError."""
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<rss version="2.0">'
            "<channel><title>PyPI</title>"
            "<item><title>mypkg 1.0.0</title></item>"
            "</channel></rss>"
        )
        mock_resp = mock.Mock()
        mock_resp.text = xml
        mock_call.return_value = mock_resp

        items = list(backend.PypiBackend.check_feed())
        self.assertEqual(len(items), 1)
        self.assertEqual(
            items[0],
            ("mypkg", "https://pypi.org/project/mypkg/", "PyPI", "1.0.0"),
        )

    @mock.patch("anitya.lib.backends.pypi.PypiBackend.call_url")
    def test_pypi_check_feed_invalid_title(self, mock_call):
        """Test check_feed handles unparseable titles gracefully without crashing."""
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<rss version="2.0">'
            "<channel><title>PyPI</title>"
            "<item><title>InvalidTitleWithoutVersion</title></item>"
            "<item><title>validpkg 2.0.0</title></item>"
            "<item><title></title></item>"
            "<item><description>Item without title tag</description></item>"
            "</channel></rss>"
        )
        mock_resp = mock.Mock()
        mock_resp.text = xml
        mock_call.return_value = mock_resp

        items = list(backend.PypiBackend.check_feed())
        self.assertEqual(len(items), 1)
        self.assertEqual(
            items[0],
            ("validpkg", "https://pypi.org/project/validpkg/", "PyPI", "2.0.0"),
        )

    @mock.patch("anitya.lib.backends.pypi.PypiBackend.call_url")
    def test_pypi_check_feed_empty_channel(self, mock_call):
        """Test check_feed handles empty feed without KeyError."""
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<rss version="2.0">'
            "<channel><title>PyPI</title>"
            "</channel></rss>"
        )
        mock_resp = mock.Mock()
        mock_resp.text = xml
        mock_call.return_value = mock_resp

        items = list(backend.PypiBackend.check_feed())
        self.assertEqual(len(items), 0)

    def test_get_version_404(self):
        """Test that a 404 response raises AnityaPluginException in get_version."""
        project = models.Project(
            name="non_existent_package",
            homepage="https://pypi.org/project/non_existent_package/",
            backend=BACKEND,
        )

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(status_code=404)
            with self.assertRaisesRegex(
                AnityaPluginException, "Package not found on PyPI"
            ):
                backend.PypiBackend.get_version(project)

    def test_get_versions_404(self):
        """Test that a 404 response raises AnityaPluginException in get_versions."""
        project = models.Project(
            name="non_existent_package",
            homepage="https://pypi.org/project/non_existent_package/",
            backend=BACKEND,
        )

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(status_code=404)
            with self.assertRaisesRegex(
                AnityaPluginException, "Package not found on PyPI"
            ):
                backend.PypiBackend.get_versions(project)

    def test_get_version_http_error(self):
        """Test that a non-200 response raises AnityaPluginException in get_version."""
        project = models.Project(
            name="python_project",
            homepage="https://pypi.org/project/python_project/",
            backend=BACKEND,
        )

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(status_code=502, reason="Bad Gateway")
            with self.assertRaisesRegex(AnityaPluginException, "502"):
                backend.PypiBackend.get_version(project)

    def test_get_versions_http_error(self):
        """Test that a non-200 response raises AnityaPluginException in get_versions."""
        project = models.Project(
            name="python_project",
            homepage="https://pypi.org/project/python_project/",
            backend=BACKEND,
        )

        with mock.patch("anitya.lib.backends.BaseBackend.call_url") as m_call:
            m_call.return_value = mock.Mock(
                status_code=503, reason="Service Unavailable"
            )
            with self.assertRaisesRegex(AnityaPluginException, "503"):
                backend.PypiBackend.get_versions(project)

    def test_is_url_valid_whitespace_and_case(self):
        """Assert whitespace and uppercase schemes are handled in is_url_valid."""
        self.assertTrue(
            backend.PypiBackend.is_url_valid("  https://pypi.org/project/requests/  ")
        )
        self.assertTrue(
            backend.PypiBackend.is_url_valid("HTTPS://pypi.org/project/requests/")
        )
        self.assertFalse(backend.PypiBackend.is_url_valid(""))

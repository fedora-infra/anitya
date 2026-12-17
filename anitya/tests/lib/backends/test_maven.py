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
anitya tests for the Maven backend.
"""

import unittest

from anitya.db import models
from anitya.lib.backends.maven import MavenBackend
from anitya.lib.exceptions import AnityaPluginException
from anitya.tests.base import DatabaseTestCase, create_distro

BACKEND = "Maven Central"


class MavenBackendTest(DatabaseTestCase):
    """Maven Central backend tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        create_distro(self.session)

    def assert_plexus_version(self, **kwargs):
        """assert_plexus_version"""
        project = models.Project(backend=BACKEND, **kwargs)
        exp = "1.3.8"
        obs = MavenBackend.get_version(project)
        self.assertEqual(obs, exp)

    def assert_invalid(self, **kwargs):
        """assert_invalid"""
        project = models.Project(backend=BACKEND, **kwargs)
        self.assertRaises(AnityaPluginException, MavenBackend.get_version, project)

    def test_maven_nonexistent(self):
        """test_maven_nonexistent"""
        self.assert_invalid(name="foo", homepage="https://example.com")

    def test_maven_coordinates_in_version_url(self):
        """test_maven_coordinates_in_version_url"""
        self.assert_plexus_version(
            name="plexus-maven-plugin",
            version_url="org.codehaus.plexus:plexus-maven-plugin",
            homepage="https://plexus.codehaus.org/",
        )

    def test_maven_coordinates_in_name(self):
        """test_maven_coordinates_in_name"""
        self.assert_plexus_version(
            name="org.codehaus.plexus:plexus-maven-plugin",
            homepage="https://plexus.codehaus.org/",
        )

    def test_maven_bad_coordinates(self):
        """test_maven_bad_coordinates"""
        self.assert_invalid(
            name="plexus-maven-plugin",
            homepage="https://plexus.codehaus.org/",
            version_url="plexus-maven-plugin",
        )

    def test_maven_get_version_by_url(self):
        """test_maven_get_version_by_url"""
        self.assert_plexus_version(
            name="plexus-maven-plugin",
            homepage="https://repo1.maven.org/maven2/"
            "org/codehaus/plexus/plexus-maven-plugin/",
        )

    def test_dots_in_artifact_id(self):
        """test_dots_in_artifact_id"""
        project = models.Project(
            backend=BACKEND,
            name="felix-gogo-shell",
            homepage="https://www.apache.org/dist/felix/",
            version_url="org.apache.felix:org.apache.felix.gogo.shell",
        )
        exp = "1.0.0"
        obs = MavenBackend.get_version(project)
        self.assertEqual(obs, exp)

    def test_get_version_url_homepage(self):
        """
        Assert that correct url is returned when project homepage is specified.
        """
        project = models.Project(
            name="test",
            homepage="https://repo1.maven.org/maven2/test/test",
            backend=BACKEND,
        )
        exp = project.homepage

        obs = MavenBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_project_version_url(self):
        """
        Assert that correct url is returned when project version_url
        is specified.
        """
        project = models.Project(
            name="test",
            homepage="https://example.org",
            version_url="test:test",
            backend=BACKEND,
        )
        exp = "https://repo1.maven.org/maven2/test/test/"

        obs = MavenBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_contains_dot(self):
        """
        Assert that correct url is returned when project version_url
        contains '.'.
        """
        project = models.Project(
            name="test",
            homepage="https://example.org",
            version_url="test.test:test",
            backend=BACKEND,
        )
        exp = "https://repo1.maven.org/maven2/test/test/test/"

        obs = MavenBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_get_version_url_wrong_homepage(self):
        """
        Assert that empty url is returned when wrong homepage is specified.
        """
        project = models.Project(
            name="test", homepage="https://example.org", backend=BACKEND
        )
        exp = ""

        obs = MavenBackend.get_version_url(project)

        self.assertEqual(obs, exp)

    def test_maven_get_versions(self):
        """test_maven_get_versions"""
        project = models.Project(
            backend=BACKEND,
            name="plexus-maven-plugin",
            version_url="org.codehaus.plexus:plexus-maven-plugin",
            homepage="https://plexus.codehaus.org/",
        )
        exp = [
            "1.1-alpha-7",
            "1.1",
            "1.1.1",
            "1.1.2",
            "1.1.3",
            "1.2",
            "1.3",
            "1.3.1",
            "1.3.2",
            "1.3.3",
            "1.3.4",
            "1.3.5",
            "1.3.6",
            "1.3.7",
            "1.3.8",
        ]
        obs = MavenBackend.get_ordered_versions(project)
        self.assertEqual(obs, exp)

    def test_get_version_url_with_url_in_version_url(self):
        """
        Assert that get_version_url extracts coordinates from Maven URLs
        and rejects non-Maven URLs in version_url.
        """
        cases = [
            (
                "https://repo1.maven.org/maven2/com/google/inject/guice/",
                "https://repo1.maven.org/maven2/com/google/inject/guice/",
            ),
            (
                "https://central.sonatype.com/artifact/org.apache.commons/commons-lang3",
                "https://repo1.maven.org/maven2/org/apache/commons/commons-lang3/",
            ),
            (
                "https://repo1.maven.org/",
                "",
            ),
            (
                "https://example.com/foo/bar",
                "",
            ),
        ]
        for vurl, exp in cases:
            project = models.Project(
                name="test",
                homepage="https://example.org",
                version_url=vurl,
                backend=BACKEND,
            )
            self.assertEqual(MavenBackend.get_version_url(project), exp)

    def test_is_url_valid(self):
        """Test the is_url_valid function of the Maven backend."""
        valid_urls = [
            "https://repo1.maven.org/maven2/plexus/plexus-compiler/",
            "http://repo1.maven.org/maven2/plexus/plexus-compiler/",
            "repo1.maven.org/maven2/plexus/plexus-compiler/",
            "https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/",
            "https://search.maven.org/artifact/org.apache.commons/commons-lang3",
            "https://central.sonatype.com/artifact/org.apache.commons/commons-lang3",
            "https://repo.maven.org/maven2/plexus/plexus-compiler/",
        ]
        for url in valid_urls:
            self.assertTrue(MavenBackend.is_url_valid(url))

        invalid_urls = [
            "https://example.com",
            "https://evil-repo1.maven.org/maven2/a/b",
            "https://repo1.maven.org.attacker.com/maven2/a/b",
            "https://example.com/?q=repo1.maven.org",
            "ftp://repo1.maven.org/maven2/a/b",
            "",
        ]
        for url in invalid_urls:
            self.assertFalse(MavenBackend.is_url_valid(url))

    def test_parse_url(self):
        """Test the parse_url function of the Maven backend."""
        expected = {
            "name": "commons-lang3",
            "homepage": (
                "https://repo1.maven.org/maven2/org/apache/commons/commons-lang3/"
            ),
            "backend": "Maven Central",
            "version_url": "org.apache.commons:commons-lang3",
            "version_scheme": "RPM",
        }

        urls = [
            "https://repo1.maven.org/maven2/org/apache/commons/commons-lang3/",
            "https://repo1.maven.org/maven2/org/apache/commons/commons-lang3",
            "http://repo1.maven.org/maven2/org/apache/commons/commons-lang3/",
            "repo1.maven.org/maven2/org/apache/commons/commons-lang3/",
            ("https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/"),
            ("https://repo1.maven.org/maven2/org/apache/commons/commons-lang3/3.12.0/"),
            (
                "https://repo1.maven.org/maven2/org/apache/commons/"
                "commons-lang3/3.12.0/commons-lang3-3.12.0.jar"
            ),
            (
                "https://repo1.maven.org/maven2/org/apache/commons/"
                "commons-lang3/maven-metadata.xml"
            ),
            "https://search.maven.org/artifact/org.apache.commons/commons-lang3",
            "search.maven.org/artifact/org.apache.commons/commons-lang3",
            (
                "https://search.maven.org/artifact/org.apache.commons/"
                "commons-lang3/3.12.0/jar"
            ),
            ("https://central.sonatype.com/artifact/org.apache.commons/commons-lang3"),
            (
                "https://central.sonatype.com/artifact/org.apache.commons/"
                "commons-lang3/3.12.0"
            ),
            (
                "https://search.maven.org/search?q=g:org.apache.commons"
                "%20AND%20a:commons-lang3"
            ),
            (
                "search.maven.org/search?q=g:org.apache.commons"
                "%20AND%20a:commons-lang3"
            ),
            (
                "https://repo1.maven.org/maven2/org/apache/commons/"
                "commons-lang3/?ref=search#files"
            ),
        ]
        for url in urls:
            self.assertEqual(MavenBackend.parse_url(url), expected)

        # Other coordinates
        res = MavenBackend.parse_url(
            "https://repo1.maven.org/maven2/com/google/inject/guice/"
        )
        self.assertEqual(res["name"], "guice")
        self.assertEqual(res["version_url"], "com.google.inject:guice")
        self.assertEqual(
            res["homepage"],
            "https://repo1.maven.org/maven2/com/google/inject/guice/",
        )

        res = MavenBackend.parse_url(
            "https://repo1.maven.org/maven2/plexus/plexus-compiler/"
        )
        self.assertEqual(res["name"], "plexus-compiler")
        self.assertEqual(res["version_url"], "plexus:plexus-compiler")
        self.assertEqual(
            res["homepage"],
            "https://repo1.maven.org/maven2/plexus/plexus-compiler/",
        )

        # Incomplete and non-Maven URLs pre-fill without raising exceptions
        partial_cases = [
            (
                "https://repo1.maven.org/",
                {
                    "name": "",
                    "homepage": "https://repo1.maven.org/",
                    "backend": "Maven Central",
                    "version_url": "",
                    "version_scheme": "RPM",
                },
            ),
            (
                "https://repo1.maven.org/maven2/",
                {
                    "name": "",
                    "homepage": "https://repo1.maven.org/maven2/",
                    "backend": "Maven Central",
                    "version_url": "",
                    "version_scheme": "RPM",
                },
            ),
            (
                "https://repo1.maven.org/maven2/plexus/",
                {
                    "name": "",
                    "homepage": "https://repo1.maven.org/maven2/plexus/",
                    "backend": "Maven Central",
                    "version_url": "",
                    "version_scheme": "RPM",
                },
            ),
            (
                "https://search.maven.org/artifact/onlygroup",
                {
                    "name": "",
                    "homepage": "https://search.maven.org/artifact/onlygroup",
                    "backend": "Maven Central",
                    "version_url": "",
                    "version_scheme": "RPM",
                },
            ),
            (
                "https://example.com",
                {
                    "name": "",
                    "homepage": "https://example.com",
                    "backend": "Maven Central",
                    "version_url": "",
                    "version_scheme": "RPM",
                },
            ),
            (
                "",
                {
                    "name": "",
                    "homepage": "",
                    "backend": "Maven Central",
                    "version_url": "",
                    "version_scheme": "RPM",
                },
            ),
        ]
        for url, exp_partial in partial_cases:
            self.assertEqual(MavenBackend.parse_url(url), exp_partial)

    def test_get_version_url_none_homepage(self):
        """Assert get_version_url handles None homepage without TypeError."""
        project = models.Project(
            name="com.google.guava:guava",
            homepage=None,
            backend=BACKEND,
        )
        self.assertEqual(
            MavenBackend.get_version_url(project),
            "https://repo1.maven.org/maven2/com/google/guava/guava/",
        )


if __name__ == "__main__":
    SUITE = unittest.TestLoader().loadTestsFromTestCase(MavenBackendTest)
    unittest.TextTestRunner(verbosity=2).run(SUITE)

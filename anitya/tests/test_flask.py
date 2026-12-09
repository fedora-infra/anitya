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
anitya tests for the flask application.
"""

import anitya_schema
import mock
from fedora_messaging import testing as fml_testing
from six.moves.urllib import parse
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from anitya import ui
from anitya.db import db, models
from anitya.lib import exceptions
from anitya.tests.base import (
    AnityaTestCase,
    DatabaseTestCase,
    create_distro,
    create_package,
    create_project,
    login_user,
)


class ShutdownSessionTests(AnityaTestCase):
    """Tests for the :func:`anitya.app.shutdown_session` function."""

    def test_session_removed_post_request(self):
        """Assert that the session is cleaned up after a request."""
        with self.flask_app.app_context():
            session = db.session
            self.assertTrue(session is db.session)
            app = self.flask_app.test_client()
            app.get("/about", follow_redirects=False)
            self.assertFalse(session is db.session)


class SettingsTests(DatabaseTestCase):
    """SettingsTests"""

    def setUp(self):
        """Set up the Flask testing environnment"""
        super().setUp()
        self.app = self.flask_app.test_client()
        self.user = models.User(email="user@fedoraproject.org", username="user")
        self.session.add(self.user)
        self.session.commit()

    def test_login_required(self):
        """Assert this view is protected and login is required."""
        output = self.app.get("/settings/", follow_redirects=False)
        self.assertEqual(output.status_code, 302)
        self.assertEqual("/login/", parse.urlparse(output.location).path)

    def test_new_token(self):
        """Assert a user can create a new API token."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/settings/", follow_redirects=False)
                self.assertEqual(output.status_code, 200)
                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {"csrf_token": csrf_token, "description": "Test token"}

                output = c.post(
                    "/settings/tokens/new", data=data, follow_redirects=True
                )

                self.assertEqual(output.status_code, 200)
                self.assertTrue(b"Test token" in output.data)

    def test_new_token_bad_csrf(self):
        """Assert a valid CSRF token is required to make a token."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                data = {"csrf_token": "no good?", "description": "Test token"}

                output = c.post(
                    "/settings/tokens/new", data=data, follow_redirects=True
                )

                self.assertEqual(output.status_code, 400)
                self.assertFalse(b"Test token" in output.data)

    def test_delete_token(self):
        """Assert a user can delete an API token."""
        token = models.ApiToken(user=self.user, description="Test token")
        self.session.add(token)
        self.session.commit()

        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/settings/", follow_redirects=False)
                self.assertEqual(output.status_code, 200)
                self.assertTrue(b"Test token" in output.data)
                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {"csrf_token": csrf_token}

                output = c.post(
                    f"/settings/tokens/delete/{token.token}/",
                    data=data,
                    follow_redirects=True,
                )

                self.assertEqual(output.status_code, 200)
                self.assertFalse(b"Test token" in output.data)
                self.assertEqual(
                    0,
                    self.session.scalar(
                        select(func.count())
                        .select_from(models.ApiToken)
                        .filter(models.ApiToken.user == self.user)
                    ),
                )

    def test_delete_invalid_token(self):
        """Assert trying to delete an invalid token fails."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/settings/", follow_redirects=False)
                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {"csrf_token": csrf_token}

                output = c.post(
                    "/settings/tokens/delete/thisprobablywillnotwork/",
                    data=data,
                    follow_redirects=True,
                )

                self.assertEqual(output.status_code, 404)

    def test_delete_token_invalid_csrf(self):
        """Assert trying to delete a token without a CSRF token fails."""
        token = models.ApiToken(user=self.user, description="Test token")
        self.session.add(token)
        self.session.commit()

        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                data = {"csrf_token": "not a valid token"}

                output = c.post(
                    f"/settings/tokens/delete/{token.token}/",
                    data=data,
                    follow_redirects=True,
                )

                self.assertEqual(output.status_code, 400)
                self.assertEqual(
                    1,
                    self.session.scalar(
                        select(func.count())
                        .select_from(models.ApiToken)
                        .filter(models.ApiToken.user == self.user)
                    ),
                )


class NewProjectFromURLTests(DatabaseTestCase):
    """Tests for the ``/project/new/url`` endpoint"""

    def setUp(self):
        """Set up the Flask testing environnment"""
        super().setUp()
        create_distro(self.session)
        self.app = self.flask_app.test_client()
        self.user = models.User(email="user@fedoraproject.org", username="user")
        self.session.add(self.user)
        self.session.commit()

    def test_protected_view(self):
        """Assert this view is protected and login is required."""
        output = self.app.get("/project/new/url", follow_redirects=False)
        self.assertEqual(output.status_code, 302)
        self.assertEqual("/login/", parse.urlparse(output.location).path)

    def test_authenticated_access(self):
        """Assert authenticated users have access to the view."""
        with login_user(self.flask_app, self.user):
            output = self.app.get("/project/new/url", follow_redirects=False)
            self.assertEqual(output.status_code, 200)

    def test_new_project_from_url(self):
        """Assert an authenticated user can create a new project"""
        with login_user(self.flask_app, self.user), self.flask_app.test_client() as c:
            output = c.get("/project/new/url", follow_redirects=False)
            self.assertEqual(output.status_code, 200)

            self.assertTrue(b"<h1>Add project</h1>" in output.data)
            self.assertTrue(
                b'<td><label for="url">Project URL</label></td>' in output.data
            )

            csrf_token = output.data.split(b'name="csrf_token" type="hidden" value="')[
                1
            ].split(b'">')[0]
            data = {
                "csrf_token": csrf_token,
                "url": "https://pypi.org/pypi/repo_manager",
            }
            output = c.post("/project/new/url", data=data, follow_redirects=True)
            self.assertEqual(output.status_code, 200)
            self.assertTrue(b"Add project" in output.data)
            self.assertTrue(
                b'name="name" required tabindex="1" type="text" value="repo_manager">'
                in output.data
            )

    def test_new_project_from_url_no_csrf(self):
        """Assert a missing CSRF token results in an HTTP 400"""
        with login_user(self.flask_app, self.user), self.flask_app.test_client() as c:
            output = c.get("/project/new/url", follow_redirects=True)
            self.assertEqual(output.status_code, 200)
            data = {
                "url": "https://pypi.python.org/pypi/repo_manager",
            }
            output = c.post("/project/new/url", data=data, follow_redirects=True)
            self.assertEqual(output.status_code, 400)
            self.assertTrue(b"<h1>Add project</h1>" in output.data)
            self.assertTrue(
                b'<td><label for="url">Project URL</label></td>' in output.data
            )

    def test_new_project_from_url_backend_not_identified(self):
        """Assert a project with an invalid backend will use custom one."""
        with login_user(self.flask_app, self.user), self.flask_app.test_client() as c:
            output = c.get("/project/new/url", follow_redirects=True)
            self.assertEqual(output.status_code, 200)
            csrf_token = output.data.split(b'name="csrf_token" type="hidden" value="')[
                1
            ].split(b'">')[0]
            data = {
                "url": "https://example.com/something",
                "csrf_token": csrf_token,
            }
            output = c.post("/project/new/url", data=data, follow_redirects=True)
            self.assertEqual(output.status_code, 200)
            self.assertTrue(b"<h1>Add project</h1>" in output.data)
            self.assertTrue(b'<option selected value="custom">' in output.data)


class NewProjectTests(DatabaseTestCase):
    """Tests for the ``/project/new`` endpoint"""

    def setUp(self):
        """Set up the Flask testing environnment"""
        super().setUp()
        create_distro(self.session)
        self.app = self.flask_app.test_client()
        self.user = models.User(email="user@fedoraproject.org", username="user")
        self.session.add(self.user)
        self.session.commit()

    def test_protected_view(self):
        """Assert this view is protected and login is required."""
        output = self.app.get("/project/new", follow_redirects=False)
        self.assertEqual(output.status_code, 302)
        self.assertEqual("/login/", parse.urlparse(output.location).path)

    def test_authenticated_access(self):
        """Assert authenticated users have access to the view."""
        with login_user(self.flask_app, self.user):
            output = self.app.get("/project/new", follow_redirects=False)
            self.assertEqual(output.status_code, 200)

    def test_trailing_slash(self):
        """Assert a trailing slash shows the form, not a search for "new"."""
        with login_user(self.flask_app, self.user):
            output = self.app.get("/project/new/", follow_redirects=False)

        self.assertEqual(output.status_code, 200)
        self.assertIn(b"<h1>Add project</h1>", output.data)

    def test_new_project(self):
        """Assert an authenticated user can create a new project"""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/new", follow_redirects=False)
                self.assertEqual(output.status_code, 200)

                self.assertTrue(b"<h1>Add project</h1>" in output.data)
                self.assertTrue(
                    b'<td><label for="regex">Regex</label></td>' in output.data
                )

                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "csrf_token": csrf_token,
                    "name": "repo_manager",
                    "homepage": "https://pypi.python.org/pypi/repo_manager",
                    "backend": "PyPI",
                    "version_scheme": "RPM",
                }
                with fml_testing.mock_sends(anitya_schema.ProjectCreated):
                    output = c.post("/project/new", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                self.assertTrue(b"Project created" in output.data)
                self.assertTrue(b"<h1>Project: repo_manager</h1>" in output.data)
            projects = models.Project.all(self.session, count=True)
            self.assertEqual(projects, 1)

    def test_new_project_no_csrf(self):
        """Assert a missing CSRF token results in an HTTP 400"""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/new", follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                data = {
                    "name": "repo_manager",
                    "homepage": "https://pypi.python.org/pypi/repo_manager",
                    "backend": "PyPI",
                    "version_scheme": "RPM",
                }
                output = c.post("/project/new", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 400)
                self.assertTrue(b"<h1>Add project</h1>" in output.data)
                self.assertTrue(
                    b'<td><label for="regex">Regex</label></td>' in output.data
                )
            projects = models.Project.all(self.session, count=True)
            self.assertEqual(projects, 0)

    def test_new_project_duplicate(self):
        """Assert duplicate projects result in a HTTP 409"""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/new", follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "csrf_token": csrf_token,
                    "name": "requests",
                    "homepage": "https://pypi.python.org/pypi/requests",
                    "backend": "PyPI",
                    "version_scheme": "RPM",
                }
                with fml_testing.mock_sends(anitya_schema.ProjectCreated):
                    output = c.post("/project/new", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)

                # Now try to recreate the same project we did above
                output = c.post("/project/new", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 409)
                self.assertFalse(b"Project created" in output.data)
                self.assertFalse(b"<h1>Project: repo_manager</h1>" in output.data)
                self.assertTrue(b'class="alert alert-info' in output.data)
                self.assertTrue(
                    b"Unable to create project since it already exists." in output.data
                )
                self.assertTrue(b"<h1>Add project</h1>" in output.data)
            projects = models.Project.all(self.session, count=True)
            self.assertEqual(projects, 1)

    def test_new_project_invalid_homepage(self):
        """Assert a project with an invalid homepage results in an HTTP 400."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/new", follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "name": "fedocal",
                    "homepage": "pypi/fedocal",
                    "backend": "PyPI",
                    "version_scheme": "RPM",
                    "csrf_token": csrf_token,
                }
                output = c.post("/project/new", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 400)
                self.assertTrue(b"<h1>Add project</h1>" in output.data)
                self.assertTrue(
                    b'<td><label for="regex">Regex</label></td>' in output.data
                )

    @mock.patch("anitya.lib.utilities._validate_backend")
    def test_new_project_invalid_validation(self, mock_validate):
        """Assert a project that fails validation results in an HTTP 400."""
        mock_validate.side_effect = exceptions.InvalidProjectException(
            "Check failed: validation"
        )
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/new", follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "name": "fedocal",
                    "homepage": "https://example.com/fedocal",
                    "backend": "PyPI",
                    "version_scheme": "RPM",
                    "csrf_token": csrf_token,
                }
                output = c.post("/project/new", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 400)
                self.assertTrue(b"<h1>Add project</h1>" in output.data)
                self.assertTrue(b"Check failed: validation" in output.data)

    def test_new_project_missing_required_version_url(self):
        """Assert custom backend without version_url fails validation and does not save."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/new", follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "name": "lenovo-thinkpad-x250",
                    "homepage": "https://example.com/x250",
                    "backend": "custom",
                    "version_scheme": "RPM",
                    "csrf_token": csrf_token,
                }
                output = c.post("/project/new", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 400)
                self.assertIn(
                    b'The "custom" backend requires a Version URL.',
                    output.data,
                )
        self.assertEqual(models.Project.all(self.session, count=True), 0)

    def test_new_project_version_url_tooltip_updates_per_backend(self):
        """Assert the version_url tooltip helper refreshes Bootstrap tooltips cleanly."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/new", follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                self.assertIn(b"function set_version_url_tooltip(title)", output.data)
                self.assertIn(
                    b"set_version_url_tooltip(version_url_title);", output.data
                )
                self.assertNotIn(
                    b'$("#version_url").prop(\'title\', "URL where to look for new releases");',
                    output.data,
                )

    @mock.patch("anitya.lib.utilities._validate_backend", return_value=None)
    def test_new_project_keeps_version_pattern_and_insecure(self, mock_validate):
        """Assert the version pattern and insecure flag are saved on creation."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/new", follow_redirects=True)
                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "name": "calendar_project",
                    "homepage": "https://example.com/calendar_project",
                    "backend": "custom",
                    "version_url": "https://example.com/calendar_project/releases",
                    "version_scheme": "Calendar",
                    "version_pattern": "YYYY.MM",
                    "insecure": "y",
                    "csrf_token": csrf_token,
                }
                with fml_testing.mock_sends(anitya_schema.ProjectCreated):
                    output = c.post("/project/new", data=data)

        self.assertEqual(output.status_code, 302)
        project = self.session.scalar(
            select(models.Project).filter_by(name="calendar_project")
        )
        self.assertEqual(project.version_pattern, "YYYY.MM")
        self.assertTrue(project.insecure)
        self.assertEqual(mock_validate.call_args.kwargs["version_pattern"], "YYYY.MM")
        self.assertTrue(mock_validate.call_args.kwargs["insecure"])

    @mock.patch("anitya.lib.utilities._validate_backend", return_value=None)
    def test_new_project_cleans_whitespace_to_none(self, mock_validate):
        """Assert whitespace-only optional fields normalize to None."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/new", follow_redirects=True)
                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "name": "whitespace_project",
                    "homepage": "https://example.com/whitespace",
                    "backend": "custom",
                    "version_scheme": "RPM",
                    "version_url": "   ",
                    "regex": "   ",
                    "version_prefix": "   ",
                    "csrf_token": csrf_token,
                }
                with fml_testing.mock_sends(anitya_schema.ProjectCreated):
                    output = c.post("/project/new", data=data)

        self.assertEqual(output.status_code, 302)
        project = self.session.scalar(
            select(models.Project).filter_by(name="whitespace_project")
        )
        self.assertIsNone(project.version_url)
        self.assertIsNone(project.regex)
        self.assertIsNone(project.version_prefix)

    @mock.patch(
        "anitya.lib.backends.pypi.PypiBackend.get_versions",
        mock.Mock(side_effect=exceptions.RateLimitException("2099-01-01T00:00:00Z")),
    )
    def test_new_project_rate_limited_validation(self):
        """Assert a project that hits rate limiting during validation is created."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/new", follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "name": "fedocal_rate_limited",
                    "homepage": "https://example.com/fedocal",
                    "backend": "PyPI",
                    "version_scheme": "RPM",
                    "check_release": "on",
                    "csrf_token": csrf_token,
                }
                with fml_testing.mock_sends(anitya_schema.ProjectCreated):
                    output = c.post("/project/new", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                self.assertTrue(b"Project created" in output.data)
                self.assertTrue(b"Initial release check was delayed" in output.data)

    @mock.patch("anitya.lib.utilities._validate_backend")
    @mock.patch("anitya.lib.utilities.check_project_release")
    def test_new_project_check_release_rate_limit(
        self, patched_check, patched_validate
    ):
        """test_new_project_check_release_rate_limit"""
        patched_validate.return_value = None
        patched_check.side_effect = exceptions.RateLimitException(
            "2099-01-01T00:00:00Z"
        )
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/new", follow_redirects=True)
                data = {
                    "name": "rate_limit_check_release",
                    "homepage": "https://example.com/test",
                    "backend": "PyPI",
                    "version_scheme": "RPM",
                    "check_release": "on",
                    "csrf_token": output.data.split(
                        b'name="csrf_token" type="hidden" value="'
                    )[1].split(b'">')[0],
                }
                with fml_testing.mock_sends(anitya_schema.ProjectCreated):
                    output = c.post("/project/new", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                self.assertTrue(b"Initial release check was delayed" in output.data)

    @mock.patch("anitya.lib.utilities._validate_backend")
    @mock.patch("anitya.lib.utilities.check_project_release")
    def test_new_project_with_check_release(self, patched_check, patched_validate):
        """test_new_project_with_check_release"""
        output = self.app.get("/project/new", follow_redirects=True)
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/new", follow_redirects=True)

                # check_release off
                data = {
                    "name": "repo_manager",
                    "homepage": "https://pypi.python.org/pypi/repo_manager",
                    "backend": "PyPI",
                    "version_scheme": "RPM",
                    "csrf_token": output.data.split(
                        b'name="csrf_token" type="hidden" value="'
                    )[1].split(b'">')[0],
                }
                with fml_testing.mock_sends(anitya_schema.ProjectCreated):
                    output = c.post("/project/new", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                self.assertTrue(b'class="alert alert-info' in output.data)
                self.assertTrue(b"Project created" in output.data)
                patched_check.assert_not_called()

                # check_release_on
                data["name"] += "xxx"
                data["check_release"] = "on"
                with fml_testing.mock_sends(anitya_schema.ProjectCreated):
                    output = c.post("/project/new", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                self.assertTrue(b'class="alert alert-info' in output.data)
                self.assertTrue(b"Project created" in output.data)
                patched_check.assert_called_once_with(mock.ANY, mock.ANY)

    @mock.patch("anitya.lib.utilities.check_project_release")
    def test_new_project_with_mapping_check_release_error(self, patched):
        """
        Assert that error when checking for new version is handled correctly
        and project with mapping is created.
        """
        patched.side_effect = exceptions.AnityaPluginException("")
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/new", follow_redirects=True)

                # check_release on
                data = {
                    "name": "repo_manager",
                    "homepage": "https://pypi.python.org/pypi/repo_manager",
                    "backend": "PyPI",
                    "version_scheme": "RPM",
                    "csrf_token": output.data.split(
                        b'name="csrf_token" type="hidden" value="'
                    )[1].split(b'">')[0],
                    "distro": "Fedora",
                    "package_name": "repo_manager",
                    "check_release": "on",
                }

                with fml_testing.mock_sends(
                    anitya_schema.ProjectCreated, anitya_schema.ProjectMapCreated
                ):
                    output = c.post("/project/new", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                patched.assert_called_once_with(mock.ANY, mock.ANY)
                self.assertTrue(b'class="alert alert-info' in output.data)
                self.assertTrue(b"Check failed" in output.data)

                projects = models.Project.all(self.session)
                self.assertEqual(len(projects), 1)
                self.assertEqual(len(projects[0].package), 1)

    def test_new_project_distro_mapping(self):
        """Assert an authenticated user can create a new project with distro mapping"""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/new", follow_redirects=False)
                self.assertEqual(output.status_code, 200)

                self.assertTrue(b"<h1>Add project</h1>" in output.data)
                self.assertTrue(
                    b'<td><label for="regex">Regex</label></td>' in output.data
                )

                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "csrf_token": csrf_token,
                    "name": "repo_manager",
                    "homepage": "https://pypi.python.org/pypi/repo_manager",
                    "backend": "PyPI",
                    "version_scheme": "RPM",
                    "distro": "Fedora",
                    "package_name": "repo_manager",
                }
                with fml_testing.mock_sends(
                    anitya_schema.ProjectCreated, anitya_schema.ProjectMapCreated
                ):
                    output = c.post("/project/new", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                self.assertTrue(b'class="alert alert-info' in output.data)
                self.assertTrue(b"Project created" in output.data)
                self.assertTrue(b"<h1>Project: repo_manager</h1>" in output.data)
            projects = models.Project.all(self.session)
            self.assertEqual(len(projects), 1)
            self.assertEqual(len(projects[0].package), 1)


class FlaskTest(DatabaseTestCase):
    """Flask tests."""

    def setUp(self):
        """Set up the environnment, ran before every tests."""
        super().setUp()

        self.flask_app.config["TESTING"] = True
        self.app = self.flask_app.test_client()
        self.user = models.User(email="user@fedoraproject.org", username="user")
        self.session.add(self.user)
        self.session.commit()

    def test_index(self):
        """Test the index function."""
        output = self.app.get("/")
        self.assertEqual(output.status_code, 200)

        self.assertTrue(b"Announce" in output.data)
        self.assertTrue(
            b"https://fedora-messaging.readthedocs.io/en/latest" in output.data
        )
        self.assertTrue(b"Search" in output.data)
        self.assertTrue(b"Browse the list of all projects" in output.data)

    def test_index_redirection(self):
        """Test redirection when session contains next_url field."""
        # Set the session variable by calling login page
        self.app.get("/login?next=%2Fproject%2F1")

        with login_user(self.flask_app, self.user):
            output = self.app.get("/")
            self.assertEqual(output.status_code, 302)
            self.assertEqual(output.headers["Location"], "/project/1")

    def test_login_arbitrary_redirection(self):
        """Test redirection when session contains outside next_url field."""
        for outside_url in ("http://example.com", "//example.com", "/\\example.com"):
            with self.subTest(outside_url=outside_url):
                self.app.get(f"/login?next={outside_url}")

                with login_user(self.flask_app, self.user):
                    output = self.app.get("/")
                    self.assertEqual(output.status_code, 302)
                    self.assertEqual(output.headers["Location"], "/")

    def test_login_link_preserves_current_page(self):
        """Test navbar Login link includes next parameter for the current page."""
        create_distro(self.session)
        create_project(self.session)

        output = self.app.get("/project/1/")
        self.assertEqual(output.status_code, 200)
        self.assertIn(b'href="/login?next=/project/1/"', output.data)

        output = self.app.get("/projects/?page=2")
        self.assertEqual(output.status_code, 200)
        self.assertIn(b'href="/login?next=/projects/?page%3D2"', output.data)

        output = self.app.get("/")
        self.assertEqual(output.status_code, 200)
        self.assertIn(b'href="/login"', output.data)

        output = self.app.get("/login?next=/project/1/")
        self.assertEqual(output.status_code, 200)
        self.assertIn(b'href="/login?next=/project/1/"', output.data)

    def test_about(self):
        """Assert the legacy about endpoint redirects to documentation"""
        output = self.app.get("/about")
        self.assertEqual(output.status_code, 302)
        self.assertEqual(output.headers["Location"], "/static/docs/index.html")

    def test_project(self):
        """Test the project function."""
        create_distro(self.session)
        create_project(self.session)

        output = self.app.get("/project/1/")
        self.assertEqual(output.status_code, 200)

        expected = b"""
            <p class="mb-0"><a property="doap:homepage" href="https://www.geany.org/"
               target="_blank" rel="noopener noreferrer">https://www.geany.org/
             </a></p>"""

        self.assertTrue(expected in output.data)

        output = self.app.get("/project/10/")
        self.assertEqual(output.status_code, 404)

    def test_project_filtered_versions_admin(self):
        """Test that filtered versions are visible to admins but hidden from public."""
        project = models.Project(
            name="filtered_ui_test",
            homepage="https://example.com/filtered-ui",
            backend="custom",
            version_filter="1.0",
        )
        self.session.add(project)
        self.session.flush()

        v = models.ProjectVersion(project_id=project.id, version="1.0.0")
        self.session.add(v)
        self.session.commit()

        # Regular user view -> shows "No version available for this package"
        output = self.app.get(f"/project/{project.id}/")
        self.assertEqual(output.status_code, 200)
        self.assertIn(b"No version available for this package", output.data)

        # Admin user view -> shows table with Filtered badge
        admin_user = models.User(
            email="admin_test@fedoraproject.org",
            username="admin_test",
            admin=True,
        )
        self.session.add(admin_user)
        self.session.commit()

        with login_user(self.flask_app, admin_user):
            admin_output = self.app.get(f"/project/{project.id}/")
            self.assertEqual(admin_output.status_code, 200)
            self.assertIn(b"Filtered", admin_output.data)
            self.assertIn(b"1.0.0", admin_output.data)

    def test_projects(self):
        """Test the projects function."""
        create_distro(self.session)
        create_project(self.session)

        output = self.app.get("/projects/")
        self.assertEqual(output.status_code, 200)

        expected = (
            b'\n          <a href="https://www.geany.org/" target="_blank" '
            b'rel="noopener noreferrer">\n'
            b"            https://www.geany.org/\n"
            b"          </a>"
        )
        self.assertTrue(expected in output.data)

        expected = (
            b'\n          <a href="https://fedorahosted.org/r2spec/" target="_blank" '
            b'rel="noopener noreferrer">\n'
            b"            https://fedorahosted.org/r2spec/\n"
            b"          </a>"
        )
        self.assertTrue(expected in output.data)

        expected = (
            b'\n          <a href="https://subsurface-divelog.org/" target="_blank" '
            b'rel="noopener noreferrer">\n'
            b"            https://subsurface-divelog.org/\n"
            b"          </a>"
        )
        self.assertTrue(expected in output.data)

        self.assertEqual(output.data.count(b'<a href="/project/'), 3)

        output = self.app.get("/projects/?page=ab")
        output = self.app.get("/projects/?sort=name_asc")
        self.assertEqual(output.status_code, 200)
        self.assertEqual(output.data.count(b'<a href="/project/'), 3)

    def test_projects_sort_applies_across_pages(self):
        """The sort order must hold across pagination, not just within a page."""
        create_distro(self.session)
        for i in range(60):
            self.session.add(
                models.Project(
                    name=f"project-{i:02d}",
                    homepage=f"https://example.com/project-{i:02d}",
                    backend="custom",
                    ecosystem_name="pypi",
                )
            )
        self.session.commit()

        page1 = self.app.get("/projects/?page=1&sort=name_desc")
        page2 = self.app.get("/projects/?page=2&sort=name_desc")
        self.assertEqual(page1.status_code, 200)
        self.assertEqual(page2.status_code, 200)

        names1 = self._project_names(page1.data)
        names2 = self._project_names(page2.data)

        self.assertEqual(len(names1), 50)
        self.assertEqual(len(names2), 10)
        self.assertEqual(set(names1) & set(names2), set())
        # In desc order, page 1's last name must come after page 2's first.
        self.assertGreater(names1[-1], names2[0])

    def test_projects_invalid_sort_falls_back(self):
        """An unknown sort key should fall back to the default ordering."""
        create_distro(self.session)
        create_project(self.session)

        output = self.app.get("/projects/?sort=garbage_asc")
        self.assertEqual(output.status_code, 200)
        self.assertEqual(output.data.count(b'<a href="/project/'), 3)

    @staticmethod
    def _project_names(html):
        import re

        return re.findall(rb'/project/\d+/">([^<]+)', html)

    def test_distros(self):
        """Test the distros function."""
        create_distro(self.session)
        create_project(self.session)

        output = self.app.get("/distros/")
        self.assertEqual(output.status_code, 200)

        expected = b"Here is the list of all the distributions"
        self.assertTrue(expected in output.data)

        output = self.app.get("/distros/?page=ab")
        self.assertEqual(output.status_code, 200)
        self.assertTrue(expected in output.data)

    def test_distro(self):
        """Test the distro function."""
        create_distro(self.session)
        create_project(self.session)

        output = self.app.get("/distro/Fedora/")
        self.assertEqual(output.status_code, 200)

        self.assertIn(b"No projects found", output.data)
        self.assertIn(b"no projects are currently monitored", output.data.lower())
        self.assertTrue(
            b'form action="/distro/Fedora/search/" role="form"' in output.data
        )
        self.assertTrue(b"<h1>Projects of Fedora monitored</h1>" in output.data)

        output = self.app.get("/distro/Fedora/?page=ab")
        self.assertEqual(output.status_code, 200)
        self.assertIn(b"No projects found", output.data)
        self.assertTrue(
            b'form action="/distro/Fedora/search/" role="form"' in output.data
        )
        self.assertTrue(b"<h1>Projects of Fedora monitored</h1>" in output.data)

    def test_distro_projects_search(self):
        """Test the distro_projects_search function."""
        create_distro(self.session)
        create_project(self.session)

        output = self.app.get("/distro/Fedora/search/gua")
        self.assertEqual(output.status_code, 200)

        self.assertIn(b"No projects found", output.data)
        self.assertIn(b'<a href="/project/new?name=gua"', output.data)
        self.assertIn(b'form action="/distro/Fedora/search/"', output.data)
        self.assertIn(b"<h1>Search projects in Fedora</h1>", output.data)

    def test_distro_projects_search_pattern(self):
        """
        Assert that `anitya.ui.distro_project_search` returns
        correct project when pattern is used.
        """
        create_distro(self.session)
        create_project(self.session)
        create_package(self.session)

        output = self.app.get("/distro/Fedora/search/g")
        self.assertEqual(output.status_code, 200)
        self.assertEqual(output.data.count(b'<a href="/project/1'), 1)

    def test_distro_projects_search_incorrect(self):
        """
        Assert that `anitya.ui.distro_project_search` returns
        correct project when incorrect page is set.
        """
        create_distro(self.session)
        create_project(self.session)
        create_package(self.session)

        output = self.app.get("/distro/Fedora/search/?page=ab")
        self.assertEqual(output.status_code, 200)
        self.assertEqual(output.data.count(b'<a href="/project/1'), 1)

    def test_distro_projects_search_exact(self):
        """
        Assert that `anitya.ui.distro_project_search` returns
        correct project when exact argument is set.
        """
        create_distro(self.session)
        create_project(self.session)
        create_package(self.session)

        output = self.app.get("/distro/Fedora/search/?exact=1")
        self.assertEqual(output.status_code, 200)
        self.assertEqual(output.data.count(b'<a href="/project/1'), 1)

    def test_distro_projects_search_flash(self):
        """
        Assert that `anitya.ui.distro_project_search` shows
        flash message when redirect happens.
        """
        create_distro(self.session)
        create_project(self.session)
        create_package(self.session)

        output = self.app.get("/distro/Fedora/search/geany*", follow_redirects=True)
        self.assertEqual(output.status_code, 200)
        self.assertTrue(b'class="alert alert-info' in output.data)

    def test_distro_projects_search_exact_match_priority(self):
        """Assert exact matches are prioritized first in distro search results."""
        create_distro(self.session)
        p_exact = models.Project(
            name="act",
            homepage="https://example.com/act",
            backend="custom",
        )
        p_prefix = models.Project(
            name="action",
            homepage="https://example.com/action",
            backend="custom",
        )
        self.session.add_all([p_exact, p_prefix])
        self.session.flush()

        pkg1 = models.Packages(
            package_name="act",
            distro_name="Fedora",
            project_id=p_exact.id,
        )
        pkg2 = models.Packages(
            package_name="action",
            distro_name="Fedora",
            project_id=p_prefix.id,
        )
        self.session.add_all([pkg1, pkg2])
        self.session.commit()

        output = self.app.get("/distro/Fedora/search/act")
        self.assertEqual(output.status_code, 200)
        act_pos = output.data.find(b">act</a>")
        action_pos = output.data.find(b">action</a>")
        self.assertNotEqual(act_pos, -1)
        self.assertNotEqual(action_pos, -1)
        self.assertLess(act_pos, action_pos)

    def test_get_extended_pattern(self):
        """Assert that get_extended_pattern performs prefix extension by default."""
        from anitya.ui import get_extended_pattern

        self.assertEqual(get_extended_pattern("act"), "act*")
        self.assertEqual(get_extended_pattern(" act "), "act*")
        self.assertEqual(get_extended_pattern("*act*"), "*act*")
        self.assertEqual(get_extended_pattern("*act"), "*act")
        self.assertEqual(get_extended_pattern("act*"), "act*")

    def test_projects_search_prefix_vs_substring(self):
        """Assert default search uses prefix matching unless wildcard is explicit."""
        p_prefix = models.Project(
            name="action",
            homepage="https://example.com/action",
            backend="custom",
        )
        p_substring = models.Project(
            name="reaction",
            homepage="https://example.com/reaction",
            backend="custom",
        )
        self.session.add_all([p_prefix, p_substring])
        self.session.commit()

        # Prefix search 'act' should match 'action' but not 'reaction'
        output = self.app.get("/projects/search/?pattern=act")
        self.assertEqual(output.status_code, 200)
        self.assertIn(b"action", output.data)
        self.assertNotIn(b"reaction", output.data)

        # Explicit substring search '*act*' should match both
        output = self.app.get("/projects/search/?pattern=*act*")
        self.assertEqual(output.status_code, 200)
        self.assertIn(b"action", output.data)
        self.assertIn(b"reaction", output.data)

    def test_projects_search_exact_match_priority(self):
        """Assert exact name matches are prioritized first in search results."""
        p_exact = models.Project(
            name="act",
            homepage="https://example.com/act",
            backend="custom",
        )
        p_prefix = models.Project(
            name="action",
            homepage="https://example.com/action",
            backend="custom",
        )
        self.session.add_all([p_exact, p_prefix])
        self.session.commit()

        output = self.app.get("/projects/search/?pattern=act&sort=name_desc")
        self.assertEqual(output.status_code, 200)
        # Even with name_desc sort, exact match should appear before non-exact
        act_pos = output.data.find(b">act</a>")
        action_pos = output.data.find(b">action</a>")
        self.assertNotEqual(act_pos, -1)
        self.assertNotEqual(action_pos, -1)
        self.assertLess(act_pos, action_pos)

    def test_search_autocomplete_markup(self):
        """Assert that master and index templates configure autocomplete on search inputs."""
        output = self.app.get("/")
        self.assertEqual(output.status_code, 200)
        self.assertIn(b'id="searchbox"', output.data)
        self.assertIn(b'id="searchbox_hero"', output.data)
        self.assertIn(b"initAutocomplete('input[name=\"pattern\"]')", output.data)
        self.assertIn(b"closest('form').submit()", output.data)

    def test_projects_search_exact_param(self):
        """Assert exact=1 searches for the exact pattern without prefix extension."""
        p1 = models.Project(
            name="act",
            homepage="https://example.com/act",
            backend="custom",
        )
        p2 = models.Project(
            name="action",
            homepage="https://example.com/action",
            backend="custom",
        )
        self.session.add_all([p1, p2])
        self.session.commit()

        output = self.app.get("/projects/search/?pattern=act&exact=1")
        self.assertEqual(output.status_code, 302)
        self.assertIn(f"/project/{p1.id}", output.location)

    def test_projects_search_exact_param_with_underscore(self):
        """Assert exact=1 finds projects with underscores without treating _ as a wildcard."""
        p_exact = models.Project(
            name="foo_bar",
            homepage="https://example.com/foo_bar",
            backend="custom",
        )
        p_other = models.Project(
            name="fooxbar",
            homepage="https://example.com/fooxbar",
            backend="custom",
        )
        self.session.add_all([p_exact, p_other])
        self.session.commit()

        output = self.app.get("/projects/search/?pattern=foo_bar&exact=1")
        self.assertEqual(output.status_code, 302)
        self.assertIn(f"/project/{p_exact.id}", output.location)

    def test_projects_search(self):
        """Test the projects_search function."""
        create_distro(self.session)
        create_project(self.session)

        output = self.app.get("/projects/search/g")
        self.assertEqual(output.status_code, 200)
        self.assertEqual(output.data.count(b'<a href="/project/1'), 1)
        self.assertIn(b'aria-label="Sort Ascending"', output.data)
        self.assertIn(b'aria-label="Sort Descending"', output.data)
        self.assertIn(b"pattern=g", output.data)

        output = self.app.get("/projects/search/geany ")
        self.assertEqual(output.status_code, 200)
        self.assertEqual(output.data.count(b'<a href="/project/1'), 1)

        output = self.app.get("/projects/search/g*")
        self.assertEqual(output.status_code, 200)
        expected = b'<a href="https://www.geany.org/" target="_blank" rel="noopener noreferrer">'
        self.assertTrue(expected in output.data)

        self.assertEqual(output.data.count(b'<a href="/project/1'), 1)

        output = self.app.get("/projects/search/?page=ab")
        self.assertEqual(output.status_code, 200)
        self.assertTrue(expected in output.data)
        self.assertEqual(output.data.count(b'<a href="/project/'), 3)

        output = self.app.get("/projects/search/?exact=1")
        self.assertEqual(output.status_code, 200)
        self.assertTrue(expected in output.data)
        self.assertEqual(output.data.count(b'<a href="/project/'), 3)

        output = self.app.get("/projects/search/geany*", follow_redirects=True)
        self.assertEqual(output.status_code, 200)
        self.assertTrue(b'class="alert alert-info' in output.data)

        expected = b"Only one result matching with an " b"exact match, redirecting"
        self.assertTrue(expected in output.data)

        if self.session.bind.dialect.name == "postgresql":
            output = self.app.get("/projects/search/geanyy")
            self.assertEqual(output.status_code, 200)
            self.assertIn(b"Did you mean:", output.data)
            self.assertIn(b"geany", output.data)

    @mock.patch("anitya.db.models.Project.suggest_name")
    def test_projects_search_suggestion(self, suggest_name):
        """Assert typo suggestions are rendered when a candidate is found."""
        create_project(self.session)
        suggest_name.return_value = self.session.get(models.Project, 1)

        output = self.app.get("/projects/search/geanyy")

        self.assertEqual(output.status_code, 200)
        self.assertIn(b"Did you mean:", output.data)
        suggest_name.assert_called_once()
        self.assertEqual(suggest_name.call_args.args[1], "geanyy")

    def test_projects_search_special_characters_urlencode(self):
        """Assert that search patterns with special characters are urlencoded in sort links."""
        create_project(self.session)
        gtk_project = models.Project(
            name="gtk+",
            homepage="https://www.gtk.org/",
            backend="custom",
        )
        gtk_extra = models.Project(
            name="gtk+-extra",
            homepage="https://www.gtk.org/extra",
            backend="custom",
        )
        self.session.add(gtk_project)
        self.session.add(gtk_extra)
        self.session.commit()

        output = self.app.get("/projects/search/?pattern=gtk%2B")
        self.assertEqual(output.status_code, 200)
        self.assertIn(b"pattern=gtk%2B", output.data)
        self.assertIn(b'aria-label="Sort Ascending"', output.data)
        self.assertIn(b'aria-label="Sort Descending"', output.data)

    def test_logout_redirect(self):
        """Assert the logout logouts user"""
        with login_user(self.flask_app, self.user):
            output = self.app.get("/logout")
            self.assertEqual(output.status_code, 302)
            self.assertEqual(output.headers["Location"], "/")

    def test_logout(self):
        """Assert the logout logouts user"""
        login_user(self.flask_app, self.user)
        output = self.app.get("/logout", follow_redirects=True)
        output = self.app.get("/project/new", follow_redirects=False)
        self.assertEqual(output.status_code, 302)
        self.assertEqual("/login/", parse.urlparse(output.location).path)

    def test_projects_search_by_name(self):
        """Test the project_name function."""
        create_project(self.session)

        output = self.app.get("/project/geany")
        self.assertEqual(output.status_code, 200)
        expected = b"<h1>Project: geany</h1>"
        self.assertTrue(expected in output.data)

    def test_projects_search_by_name_slash(self):
        """Assert that `anitya.ui.project_name` renders
        page with correct project."""
        create_project(self.session)

        output = self.app.get("/project/geany/")
        self.assertEqual(output.status_code, 200)
        expected = b"<h1>Project: geany</h1>"
        self.assertTrue(expected in output.data)

    def test_projects_search_by_name_incorrect_page(self):
        """
        Assert that `anitya.ui.project_name` automatically
        converts incorrect page value.
        """
        create_project(self.session)
        expected = b"<h1>Project: geany</h1>"

        output = self.app.get("/project/geany/?page=ab")
        self.assertEqual(output.status_code, 200)
        self.assertTrue(expected in output.data)

    def test_projects_search_by_name_pattern(self):
        """
        Assert that `anitya.ui.project_name` renders correct
        project if pattern name is provided.
        """
        create_project(self.session)
        project = models.Project(
            name="geany_project",
            homepage="https://example.com/geany_project",
            backend="PyPI",
            ecosystem_name="pypi",
        )
        self.session.add(project)
        self.session.commit()

        output = self.app.get("/project/geany*/")
        self.assertEqual(output.status_code, 200)
        self.assertEqual(output.data.count(b'<a href="/project/'), 2)

    def test_projects_updated(self):
        """
        Assert that `anitya.ui.project_updated` renders
        correct projects.
        """
        create_project(self.session)

        for project in self.session.query(models.Project).filter(
            models.Project.id == 1
        ):
            project.check_successful = True
        self.session.commit()

        output = self.app.get("/projects/updates/")
        self.assertEqual(output.status_code, 200)
        self.assertEqual(output.data.count(b'<a href="/project/1'), 1)

    def test_projects_updated_incorrect_page(self):
        """
        Assert that `anitya.ui.project_updated` automatically
        changes incorrect page.
        """
        create_project(self.session)
        for project in self.session.query(models.Project).filter(
            models.Project.id == 1
        ):
            project.check_successful = True
        self.session.commit()

        output = self.app.get("/projects/updates/?page=ab")
        self.assertEqual(output.status_code, 200)
        self.assertEqual(output.data.count(b'<a href="/project/1'), 1)

    def test_projects_updated_incorrect_status(self):
        """
        Assert that `anitya.ui.project_updated` shows flash message
        when incorrect status is provided.
        """
        create_project(self.session)
        for project in self.session.query(models.Project).filter(
            models.Project.id == 1
        ):
            project.check_successful = True
        self.session.commit()

        output = self.app.get("/projects/updates/status")
        expected1 = (
            b"status is invalid, you should use one of: "
            b"updated, failed, never_updated, archived; using default: "
            b"`updated`"
        )
        expected2 = (
            b"Returning all the projects regardless of how/if their version was "
            b"retrieved correctly"
        )
        self.assertEqual(output.status_code, 200)
        self.assertTrue(b'class="alert alert-warning' in output.data)
        self.assertTrue(b'class="alert alert-info' in output.data)
        self.assertTrue(expected1 in output.data)
        self.assertTrue(expected2 in output.data)

    def _create_updated_projects(self, count):
        for index in range(count):
            self.session.add(
                models.Project(
                    name=f"project-{index}",
                    homepage=f"https://example.com/project-{index}",
                    backend="custom",
                    check_successful=True,
                )
            )
        self.session.commit()

    def test_projects_updated_full_page(self):
        """Assert a regular request gets the full page around the table."""
        self._create_updated_projects(1)

        output = self.app.get("/projects/updates/")

        self.assertEqual(output.status_code, 200)
        self.assertIn(b"<!DOCTYPE html>", output.data)
        self.assertIn(b'id="updates-table-container"', output.data)
        self.assertIn(b"project-0", output.data)
        self.assertIn("HX-Request", output.headers["Vary"])

    def test_projects_updated_htmx_fragment(self):
        """Assert an HTMX request only gets the table fragment."""
        self._create_updated_projects(51)

        output = self.app.get("/projects/updates/", headers={"HX-Request": "true"})

        self.assertEqual(output.status_code, 200)
        self.assertNotIn(b"<!DOCTYPE html>", output.data)
        self.assertNotIn(b'id="updates-table-container"', output.data)
        self.assertIn(b"1 / 2", output.data)
        self.assertIn(b'hx-get="/projects/updates/updated?page=2"', output.data)
        self.assertIn("HX-Request", output.headers["Vary"])

    def test_projects_updated_htmx_keeps_filters(self):
        """Assert pagination links in the fragment keep the search filters."""
        self._create_updated_projects(51)

        output = self.app.get(
            "/projects/updates/updated?page=2&name=project*",
            headers={"HX-Request": "true"},
        )

        self.assertEqual(output.status_code, 200)
        self.assertIn(b"2 / 2", output.data)
        self.assertIn(
            b'hx-get="/projects/updates/updated?page=1&amp;name=project*"', output.data
        )

    def test_projects_updated_htmx_history_restore(self):
        """Assert an HTMX history restore gets the full page, not a fragment."""
        self._create_updated_projects(1)

        output = self.app.get(
            "/projects/updates/",
            headers={"HX-Request": "true", "HX-History-Restore-Request": "true"},
        )

        self.assertEqual(output.status_code, 200)
        self.assertIn(b"<!DOCTYPE html>", output.data)
        self.assertIn(b'id="updates-table-container"', output.data)

    def test_projects_updated_failed_excludes_archived(self):
        """Assert archived projects do not appear in /projects/updates/failed."""
        create_project(self.session)
        projects = self.session.query(models.Project).order_by(models.Project.id).all()
        projects[0].check_successful = False
        projects[0].error_counter = 3
        projects[0].archived = True
        projects[1].check_successful = False
        projects[1].error_counter = 1
        projects[1].archived = False
        self.session.commit()

        output = self.app.get("/projects/updates/failed")

        self.assertEqual(output.status_code, 200)
        self.assertNotIn(
            f'<a href="/project/{projects[0].id}'.encode("utf-8"), output.data
        )
        self.assertIn(
            f'<a href="/project/{projects[1].id}'.encode("utf-8"), output.data
        )


class SimilarProjectsTests(DatabaseTestCase):
    """Tests for the ``/projects/similar`` endpoint."""

    def setUp(self):
        super().setUp()
        create_project(self.session)
        self.app = self.flask_app.test_client()

    def test_no_parameters(self):
        """Assert nothing is rendered without a name or homepage."""
        output = self.app.get("/projects/similar")

        self.assertEqual(output.status_code, 200)
        self.assertEqual(output.data.strip(), b"")

    def test_similar_name(self):
        """Assert projects whose name starts with the given name are listed."""
        output = self.app.get("/projects/similar?name=gea")

        self.assertEqual(output.status_code, 200)
        self.assertIn(b"Projects with a similar name", output.data)
        self.assertIn(b'<a href="/project/1/"', output.data)
        self.assertNotIn(b"Projects with the same homepage", output.data)
        self.assertNotIn(b"subsurface", output.data)

    def test_same_homepage(self):
        """Assert projects with exactly the given homepage are listed."""
        output = self.app.get(
            "/projects/similar", query_string={"homepage": "https://www.geany.org/"}
        )

        self.assertEqual(output.status_code, 200)
        self.assertIn(b"Projects with the same homepage", output.data)
        self.assertIn(b"geany", output.data)
        self.assertNotIn(b"Projects with a similar name", output.data)

    def test_name_is_escaped(self):
        """Assert project names are HTML-escaped in the fragment."""
        self.session.add(
            models.Project(
                name="<b>bold</b>",
                homepage="https://example.com/bold",
                backend="custom",
            )
        )
        self.session.commit()

        output = self.app.get("/projects/similar", query_string={"name": "<b>"})

        self.assertIn(b"&lt;b&gt;bold&lt;/b&gt;", output.data)
        self.assertNotIn(b"<b>bold</b>", output.data)

    def test_edited_project_excluded(self):
        """Assert the project being edited isn't listed as its own duplicate."""
        output = self.app.get(
            "/projects/similar",
            query_string={
                "name": "geany",
                "homepage": "https://www.geany.org/",
                "project_id": 1,
            },
        )

        self.assertEqual(output.status_code, 200)
        self.assertEqual(output.data.strip(), b"")


class CheckProjectSettingsTests(DatabaseTestCase):
    """Tests for the ``/project/check`` and ``/project/<id>/check`` endpoints."""

    def setUp(self):
        super().setUp()
        create_distro(self.session)
        create_project(self.session)
        self.user = models.User(email="user@fedoraproject.org", username="user")
        self.session.add(self.user)
        self.session.commit()

    def _form_data(self, client, form_url, **overrides):
        output = client.get(form_url)
        csrf_token = output.data.split(b'name="csrf_token" type="hidden" value="')[
            1
        ].split(b'">')[0]
        data = {
            "csrf_token": csrf_token,
            "name": "repo_manager",
            "homepage": "https://pypi.python.org/pypi/repo_manager",
            "backend": "PyPI",
            "version_scheme": "RPM",
        }
        data.update(overrides)
        return data

    def test_protected_view(self):
        """Assert login is required."""
        output = self.flask_app.test_client().post("/project/check")

        self.assertEqual(output.status_code, 302)
        self.assertEqual("/login/", parse.urlparse(output.location).path)

    def test_invalid_form(self):
        """Assert form errors are rendered with their field labels."""
        with login_user(self.flask_app, self.user):
            output = self.flask_app.test_client().post(
                "/project/check", data={"name": "repo_manager"}
            )

        self.assertEqual(output.status_code, 200)
        self.assertIn(b"Fix the form before testing the check", output.data)
        self.assertIn(b"Homepage: This field is required.", output.data)
        self.assertIn(b"CSRF Token", output.data)

    @mock.patch("anitya.lib.utilities.check_project_release", return_value=["1.0.0"])
    def test_new_project(self, mock_check):
        """Assert a check of a new project renders the versions found."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as client:
                data = self._form_data(client, "/project/new")
                output = client.post("/project/check", data=data)

        self.assertEqual(output.status_code, 200)
        self.assertIn(b"alert-success", output.data)
        self.assertIn(b"1.0.0", output.data)
        project = mock_check.call_args.args[0]
        self.assertEqual(project.name, "repo_manager")
        self.assertEqual(mock_check.call_args.kwargs, {"test": True})

    def test_new_project_already_exists(self):
        """Assert a collision with an existing project is rendered as an error."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as client:
                data = self._form_data(
                    client,
                    "/project/new",
                    name="geany",
                    homepage="https://www.geany.org/",
                    backend="custom",
                )
                output = client.post("/project/check", data=data)

        self.assertEqual(output.status_code, 200)
        self.assertIn(b"alert-danger", output.data)
        self.assertIn(b"Unable to create project since it already exists.", output.data)

    @mock.patch("anitya.lib.utilities.check_project_release", return_value=["2.0"])
    def test_existing_project(self, mock_check):
        """Assert a check of an edited project runs against that project."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as client:
                data = self._form_data(
                    client,
                    "/project/1/edit",
                    name="geany",
                    homepage="https://www.geany.org/",
                    backend="custom",
                )
                output = client.post("/project/1/check", data=data)

        self.assertEqual(output.status_code, 200)
        self.assertIn(b"alert-success", output.data)
        self.assertIn(b"2.0", output.data)
        self.assertEqual(mock_check.call_args.args[0].id, 1)

    @mock.patch(
        "anitya.lib.utilities.check_project_release",
        side_effect=exceptions.AnityaPluginException("upstream is down"),
    )
    def test_check_failure_discards_changes(self, mock_check):
        """Assert a failed check is rendered and the edited values aren't kept."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as client:
                data = self._form_data(
                    client,
                    "/project/1/edit",
                    name="geany-renamed",
                    homepage="https://www.geany.org/",
                    backend="custom",
                )
                output = client.post("/project/1/check", data=data)

        self.assertEqual(output.status_code, 200)
        self.assertIn(b"alert-danger", output.data)
        self.assertIn(b"upstream is down", output.data)
        project = self.session.get(models.Project, 1)
        self.assertEqual(project.name, "geany")

    def test_missing_project(self):
        """Assert checking a project that doesn't exist returns HTTP 404."""
        with login_user(self.flask_app, self.user):
            output = self.flask_app.test_client().post("/project/42/check")

        self.assertEqual(output.status_code, 404)

    def test_archived_project(self):
        """Assert checking an archived project returns HTTP 404."""
        project = self.session.get(models.Project, 1)
        project.archived = True
        self.session.commit()

        with login_user(self.flask_app, self.user):
            output = self.flask_app.test_client().post("/project/1/check")

        self.assertEqual(output.status_code, 404)


class EditProjectTests(DatabaseTestCase):
    """EditProjectTests"""

    def setUp(self):
        """Set up the Flask testing environnment"""
        super().setUp()
        self.app = self.flask_app.test_client()
        # Make a user to login with
        self.user = models.User(email="user@fedoraproject.org", username="user")
        self.session.add(self.user)
        self.session.commit()
        create_distro(self.session)
        create_project(self.session)

    def test_protected_view(self):
        """Assert this view is protected and login is required."""
        with self.flask_app.test_client() as client:
            output = client.get("/project/1/edit", follow_redirects=False)
            self.assertEqual(output.status_code, 302)
            self.assertEqual("/login/", parse.urlparse(output.location).path)

    def test_authenticated_access(self):
        """Assert authenticated users have access to the view."""
        with login_user(self.flask_app, self.user):
            output = self.app.get("/project/1/edit", follow_redirects=False)
            self.assertEqual(output.status_code, 200)

    def test_non_existing_project(self):
        """Assert trying to edit a project that doesn't exist returns HTTP 404."""
        with login_user(self.flask_app, self.user):
            output = self.app.get("/project/idonotexist/edit", follow_redirects=False)
            self.assertEqual(output.status_code, 404)

    def test_archived_project(self):
        """Assert trying to edit a project that is archived returns HTTP 404."""
        project = self.session.scalar(
            select(models.Project).filter(models.Project.id == 1)
        )
        project.archived = True
        self.session.add(project)
        self.session.commit()
        with login_user(self.flask_app, self.user):
            output = self.app.get("/project/1/edit", follow_redirects=False)
            self.assertEqual(output.status_code, 404)

    def test_no_csrf_token(self):
        """Assert trying to edit a project without a CSRF token results in no change."""
        with login_user(self.flask_app, self.user):
            data = {
                "name": "repo_manager",
                "homepage": "https://pypi.python.org/pypi/repo_manager",
                "backend": "PyPI",
                "version_scheme": "RPM",
            }

            output = self.app.post("/project/1/edit", data=data)
            self.assertEqual(200, output.status_code)
            self.assertEqual(
                "geany",
                self.session.scalar(
                    select(models.Project).filter(models.Project.id == 1)
                ).name,
            )

    def test_edit_project(self):
        """Test the edit_project function."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/1/edit", follow_redirects=False)
                self.assertEqual(output.status_code, 200)

                self.assertTrue(b"<h1>Edit project</h1>" in output.data)
                self.assertTrue(
                    b'<td><label for="regex">Regex</label></td>' in output.data
                )

                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "name": "repo_manager",
                    "homepage": "https://pypi.python.org/pypi/repo_manager",
                    "backend": "PyPI",
                    "version_scheme": "RPM",
                    "csrf_token": csrf_token,
                }

                with fml_testing.mock_sends(anitya_schema.ProjectEdited):
                    output = c.post("/project/1/edit", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                self.assertTrue(b'class="alert alert-info' in output.data)
                self.assertTrue(b"Project edited" in output.data)
                self.assertTrue(b"<h1>Project: repo_manager</h1>" in output.data)

    def test_edit_project_no_change(self):
        """Test the edit_project function."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/1/edit", follow_redirects=False)
                self.assertEqual(output.status_code, 200)

                self.assertTrue(b"<h1>Edit project</h1>" in output.data)
                self.assertTrue(
                    b'<td><label for="regex">Regex</label></td>' in output.data
                )

                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "csrf_token": csrf_token,
                    "name": "geany",
                    "homepage": "https://www.geany.org/",
                    "backend": "custom",
                    "version_scheme": "RPM",
                }

                output = c.post("/project/1/edit", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                self.assertTrue(b'class="alert alert-info' in output.data)
                self.assertTrue(b"Project edited - No changes were made" in output.data)

    def test_edit_to_duplicate_project(self):
        """Assert trying to edit a project to make a duplicate fails."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/1/edit", follow_redirects=False)
                self.assertEqual(output.status_code, 200)
                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "name": "R2spec",
                    "homepage": "https://fedorahosted.org/r2spec/",
                    "backend": "folder",
                    "version_scheme": "RPM",
                    "csrf_token": csrf_token,
                }

                with fml_testing.mock_sends(anitya_schema.ProjectEdited):
                    output = c.post("/project/1/edit", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                self.assertTrue(b'class="alert alert-warning' in output.data)
                self.assertTrue(
                    b"Could not edit this project. Is there "
                    b"already a project with these name and homepage?" in output.data
                )
                self.assertTrue(b"<h1>Project: geany</h1>" in output.data)
                self.assertEqual(
                    "geany",
                    self.session.scalar(
                        select(models.Project).filter(models.Project.id == 1)
                    ).name,
                )

    @mock.patch("anitya.lib.utilities.check_project_release")
    def test_with_check_release(self, patched):
        """Assert when ``check_release='on'`` it checks the project's release."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/1/edit", follow_redirects=False)
                self.assertEqual(output.status_code, 200)
                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "name": "repo_manager",
                    "homepage": "https://pypi.python.org/pypi/repo_manager",
                    "backend": "PyPI",
                    "version_scheme": "RPM",
                    "csrf_token": csrf_token,
                    "check_release": "on",
                }
                with fml_testing.mock_sends(anitya_schema.ProjectEdited):
                    output = c.post("/project/1/edit", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                self.assertTrue(b'class="alert alert-info' in output.data)
                self.assertTrue(b"Project edited" in output.data)
                patched.assert_called_once_with(mock.ANY, mock.ANY)


class MapProjectTests(DatabaseTestCase):
    """Tests for the :func:`anitya.ui.map_project` view."""

    def setUp(self):
        super().setUp()
        create_distro(self.session)
        create_project(self.session)
        self.client = self.flask_app.test_client()
        self.user = models.User(email="user@fedoraproject.org", username="user")
        self.session.add(self.user)
        self.session.commit()

    def test_protected_view(self):
        """Assert this view is protected and login is required."""
        output = self.client.get("/project/1/map", follow_redirects=False)
        self.assertEqual(output.status_code, 302)
        self.assertEqual("/login/", parse.urlparse(output.location).path)

    def test_authenticated_access(self):
        """Assert authenticated users have access to the view."""
        with login_user(self.flask_app, self.user):
            output = self.client.get("/project/1/map", follow_redirects=False)
            self.assertEqual(output.status_code, 200)

    def test_non_existing_project(self):
        """Assert trying to edit a project that doesn't exist returns HTTP 404."""
        with login_user(self.flask_app, self.user):
            output = self.client.get("/project/idonotexist/map", follow_redirects=False)
            self.assertEqual(output.status_code, 404)

    def test_no_csrf_token(self):
        """Assert trying to edit a project without a CSRF token results in no change."""
        with login_user(self.flask_app, self.user):
            data = {"package_name": "geany", "distro": "CentOS"}
            output = self.client.post(
                "/project/1/map", data=data, follow_redirects=False
            )
            self.assertEqual(output.status_code, 200)
            self.assertEqual(
                0,
                self.session.scalar(select(func.count()).select_from(models.Packages)),
            )

    def test_map_project(self):
        """Assert projects can be mapped to distributions."""
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/1/map")
                self.assertEqual(output.status_code, 200)

                self.assertTrue(b"<h1>Project: geany</h1>" in output.data)
                self.assertTrue(
                    b'<td><label for="distro">Distribution</label></td>' in output.data
                )

                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "package_name": "geany",
                    "distro": "Fedora",
                    "csrf_token": csrf_token,
                }

                with fml_testing.mock_sends(anitya_schema.ProjectMapCreated):
                    output = c.post("/project/1/map", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                self.assertTrue(b'class="alert alert-info' in output.data)
                self.assertTrue(b"Mapping added" in output.data)
                self.assertTrue(b"<h1>Project: geany</h1>" in output.data)
                self.assertEqual(
                    1,
                    self.session.scalar(
                        select(func.count()).select_from(models.Packages)
                    ),
                )

    def test_map_same_distro(self):
        """
        Assert that projects can't have two mappings with the same name to the
        same distribution.
        """
        with login_user(self.flask_app, self.user):
            with self.flask_app.test_client() as c:
                output = c.get("/project/1/map")
                csrf_token = output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "package_name": "geany",
                    "distro": "Fedora",
                    "csrf_token": csrf_token,
                }

                with fml_testing.mock_sends(anitya_schema.ProjectMapCreated):
                    output = c.post("/project/1/map", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                output = c.post("/project/1/map", data=data, follow_redirects=True)
                self.assertEqual(output.status_code, 200)
                self.assertTrue(b'class="alert alert-danger' in output.data)
                self.assertTrue(
                    b"Could not edit the mapping of geany on "
                    b"Fedora, there is already a package geany on Fedora "
                    b'as part of the project <a href="/project/1/">geany'
                    b"</a>." in output.data
                )
                self.assertTrue(b"<h1>Project: geany</h1>" in output.data)


class EditProjectMappingTests(DatabaseTestCase):
    """Tests for the :func:`anitya.ui.edit_project_mapping` view."""

    def setUp(self):
        super().setUp()

        # Set up a mapping to edit
        self.user = models.User(email="user@fedoraproject.org", username="user")
        self.session.add(self.user)
        self.distro1 = models.Distro(name="CentOS")
        self.distro2 = models.Distro(name="Fedora")
        self.project = models.Project(
            name="python_project",
            homepage="https://example.com/python_project",
            backend="PyPI",
            ecosystem_name="pypi",
        )
        self.package = models.Packages(
            package_name="python_project",
            distro_name=self.distro1.name,
            project=self.project,
        )
        self.session.add_all(
            [self.user, self.distro1, self.distro2, self.project, self.package]
        )
        self.session.commit()
        self.client = self.flask_app.test_client()

    def test_edit_project_mapping_package_name(self):
        """Assert a project's package name can be edited."""
        with login_user(self.flask_app, self.user):
            pre_edit_output = self.client.get("/project/1/map/1")
            csrf_token = pre_edit_output.data.split(
                b'name="csrf_token" type="hidden" value="'
            )[1].split(b'">')[0]
            data = {
                "package_name": "Python Project",
                "distro": self.distro1.name,
                "csrf_token": csrf_token,
            }
            with fml_testing.mock_sends(anitya_schema.ProjectMapEdited):
                output = self.client.post(
                    "/project/1/map/1", data=data, follow_redirects=True
                )

            self.assertEqual(pre_edit_output.status_code, 200)
            self.assertEqual(output.status_code, 200)

            packages = self.session.scalars(select(models.Packages)).all()
            self.assertEqual(1, len(packages))
            self.assertEqual("Python Project", packages[0].package_name)

    def test_edit_project_mapping_distro(self):
        """Assert a project's package distro can be edited."""
        with login_user(self.flask_app, self.user):
            pre_edit_output = self.client.get("/project/1/map/1")
            csrf_token = pre_edit_output.data.split(
                b'name="csrf_token" type="hidden" value="'
            )[1].split(b'">')[0]
            data = {
                "package_name": self.project.name,
                "distro": self.distro2.name,
                "csrf_token": csrf_token,
            }
            with fml_testing.mock_sends(anitya_schema.ProjectMapEdited):
                output = self.client.post(
                    "/project/1/map/1", data=data, follow_redirects=True
                )

            self.assertEqual(pre_edit_output.status_code, 200)
            self.assertEqual(output.status_code, 200)

            packages = self.session.scalars(select(models.Packages)).all()
            self.assertEqual(1, len(packages))
            self.assertEqual(self.distro2.name, packages[0].distro_name)

    def test_clashing_package_name(self):
        """Assert two projects can't map to the same package name in a distro."""
        # Set up a package to clash with.
        best_project = models.Project(
            name="best_project",
            homepage="https://example.com/best_project",
            backend="PyPI",
            ecosystem_name="pypi",
        )
        best_package = models.Packages(
            package_name="best_project",
            distro_name=self.distro1.name,
            project=best_project,
        )
        self.session.add_all([best_project, best_package])
        self.session.commit()

        with login_user(self.flask_app, self.user):
            pre_edit_output = self.client.get("/project/1/map/1")
            csrf_token = pre_edit_output.data.split(
                b'name="csrf_token" type="hidden" value="'
            )[1].split(b'">')[0]
            data = {
                "package_name": self.project.name,
                "distro": self.distro1.name,
                "csrf_token": csrf_token,
            }
            output = self.client.post(
                "/project/1/map/1", data=data, follow_redirects=True
            )

            self.assertEqual(output.status_code, 200)
            self.assertEqual(
                2,
                self.session.scalar(select(func.count()).select_from(models.Packages)),
            )
            self.assertEqual(
                1,
                self.session.scalar(
                    select(func.count())
                    .select_from(models.Packages)
                    .filter(models.Packages.package_name == "best_project")
                ),
            )
            self.assertEqual(
                1,
                self.session.scalar(
                    select(func.count())
                    .select_from(models.Packages)
                    .filter(models.Packages.package_name == "python_project")
                ),
            )
            self.assertTrue(b"Could not edit the mapping" in output.data)

    def test_invalid_map_id(self):
        """Assert trying to edit a mapping with an invalid package ID returns HTTP 404."""
        with login_user(self.flask_app, self.user):
            output = self.client.post("/project/1/map/42", data={})
            self.assertEqual(output.status_code, 404)

    def test_invalid_project_id(self):
        """Assert trying to edit a mapping with an invalid project ID returns HTTP 404."""
        with login_user(self.flask_app, self.user):
            output = self.client.post("/project/42/map/1", data={})
            self.assertEqual(output.status_code, 404)

    def test_mismatched_project_and_package(self):
        """Assert editing a mapping belonging to another project returns HTTP 404."""
        other_project = models.Project(
            name="other_project",
            homepage="https://example.com/other_project",
            backend="PyPI",
            ecosystem_name="pypi",
        )
        self.session.add(other_project)
        self.session.commit()

        with login_user(self.flask_app, self.user):
            get_output = self.client.get(
                f"/project/{other_project.id}/map/{self.package.id}"
            )
            self.assertEqual(get_output.status_code, 404)

            post_output = self.client.post(
                f"/project/{other_project.id}/map/{self.package.id}", data={}
            )
            self.assertEqual(post_output.status_code, 404)

    def test_anitya_exception(self):
        """Assert handling of exception."""
        with mock.patch.object(
            db.session, "flush", mock.Mock(side_effect=[SQLAlchemyError(), None])
        ):
            with login_user(self.flask_app, self.user):
                pre_edit_output = self.client.get("/project/1/map/1")
                csrf_token = pre_edit_output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {
                    "package_name": self.project.name,
                    "distro": self.distro2.name,
                    "csrf_token": csrf_token,
                }
                output = self.client.post(
                    "/project/1/map/1", data=data, follow_redirects=True
                )

                self.assertEqual(output.status_code, 200)
                self.assertTrue(
                    b"Could not add the mapping of python_project to Fedora, "
                    b"please inform an admin." in output.data
                )


class AddDistroTests(DatabaseTestCase):
    """Tests for the :func:`anitya.admin.add_distro` view function."""

    def setUp(self):
        super().setUp()

        # Add a regular user and an admin user
        self.user = models.User(email="user@fedoraproject.org", username="user")
        self.session.add(self.user)

        self.admin = models.User(email="admin@example.com", username="admin")
        self.session.add_all([self.admin])
        self.session.commit()

        self.client = self.flask_app.test_client()

    def test_no_csrf_token(self):
        """Assert submitting without a CSRF token, no change is made."""
        with login_user(self.flask_app, self.user):
            output = self.client.post("/distro/add", data={"name": "Fedora"})
            self.assertEqual(200, output.status_code)
            self.assertEqual(
                0, self.session.scalar(select(func.count()).select_from(models.Distro))
            )

    def test_invalid_csrf_token(self):
        """Assert submitting with an invalid CSRF token, no change is made."""
        with login_user(self.flask_app, self.user):
            output = self.client.post(
                "/distro/add", data={"csrf_token": "abc", "name": "Fedora"}
            )
            self.assertEqual(200, output.status_code)
            self.assertEqual(
                0, self.session.scalar(select(func.count()).select_from(models.Distro))
            )

    def test_trailing_slash(self):
        """Assert a trailing slash shows the form, not a distro named "add"."""
        with login_user(self.flask_app, self.user):
            output = self.client.get("/distro/add/", follow_redirects=False)

        self.assertEqual(output.status_code, 200)
        self.assertIn(b"<h1>Add a new distribution</h1>", output.data)

    def test_add_distro(self):
        """Assert admins can add distributions."""
        with login_user(self.flask_app, self.user):
            output = self.client.get("/distro/add")
            csrf_token = output.data.split(b'name="csrf_token" type="hidden" value="')[
                1
            ].split(b'">')[0]
            data = {"name": "Fedora", "csrf_token": csrf_token}

            with fml_testing.mock_sends(anitya_schema.DistroCreated):
                output = self.client.post(
                    "/distro/add", data=data, follow_redirects=True
                )

            self.assertEqual(200, output.status_code)
            self.assertTrue(b"Distribution added" in output.data)

    def test_duplicate_distro(self):
        """Assert trying to create a duplicate distribution results in HTTP 409."""
        with login_user(self.flask_app, self.user):
            output = self.client.get("/distro/add")
            csrf_token = output.data.split(b'name="csrf_token" type="hidden" value="')[
                1
            ].split(b'">')[0]
            data = {"name": "Fedora", "csrf_token": csrf_token}

            with fml_testing.mock_sends(anitya_schema.DistroCreated):
                create_output = self.client.post(
                    "/distro/add", data=data, follow_redirects=True
                )
                self.assertEqual(200, output.status_code)

            dup_output = self.client.post(
                "/distro/add", data=data, follow_redirects=True
            )
            self.assertEqual(200, output.status_code)

            self.assertTrue(b"Distribution added" in create_output.data)
            self.assertTrue(b"Could not add this distro" in dup_output.data)


class FlagProjecTests(DatabaseTestCase):
    """Tests for the :func:`anitya.ui.flag_project` view."""

    def setUp(self):
        super().setUp()

        create_project(self.session)
        self.user = models.User(email="user@fedoraproject.org", username="user")
        self.session.add(self.user)
        self.session.commit()
        self.client = self.flask_app.test_client()

    def test_flag_project(self):
        """Assert flaging project."""
        with login_user(self.flask_app, self.user):
            pre_edit_output = self.client.get("/project/1/flag")
            csrf_token = pre_edit_output.data.split(
                b'name="csrf_token" type="hidden" value="'
            )[1].split(b'">')[0]
            data = {"reason": "Unfit for humanity", "csrf_token": csrf_token}
            with fml_testing.mock_sends(anitya_schema.ProjectFlag):
                output = self.client.post(
                    "/project/1/flag", data=data, follow_redirects=True
                )

            self.assertEqual(output.status_code, 200)
            flags = self.session.query(models.ProjectFlag).all()
            self.assertEqual(len(flags), 1)
            self.assertEqual(flags[0].project_id, 1)

    def test_invalid_project(self):
        """Assert abort with invalid project."""
        with login_user(self.flask_app, self.user):
            output = self.client.get("/project/99/flag")
            self.assertEqual(output.status_code, 404)

    def test_anitya_exception(self):
        """Assert handling of exception."""
        with mock.patch.object(
            db.session, "flush", mock.Mock(side_effect=[SQLAlchemyError(), None])
        ):
            with login_user(self.flask_app, self.user):
                pre_edit_output = self.client.get("/project/1/flag")
                csrf_token = pre_edit_output.data.split(
                    b'name="csrf_token" type="hidden" value="'
                )[1].split(b'">')[0]
                data = {"reason": "Unfit for humanity", "csrf_token": csrf_token}
                with fml_testing.mock_sends():
                    output = self.client.post(
                        "/project/1/flag", data=data, follow_redirects=True
                    )

                self.assertEqual(output.status_code, 200)
                self.assertTrue(b"Could not flag this project." in output.data)


class UiTests(DatabaseTestCase):
    """Tests for the functions in `anitya.ui` class."""

    def test_format_examples(self):
        """Assert format examples testing."""
        output = ui.format_examples(["http://example.com"])

        self.assertEqual(output, "<a href='http://example.com'>http://example.com</a> ")

    def test_format_examples_none(self):
        """Assert format examples testing."""
        output = ui.format_examples(None)

        self.assertEqual(output, "")

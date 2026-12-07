# -*- coding: utf-8 -*-
#
# This file is part of the Anitya project.
# Copyright (C) 2017  Red Hat, Inc.
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program; if not, write to the Free Software
# Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301  USA
"""Tests for the :mod:`anitya.authentication` module."""

import uuid

import mock
import six
from six.moves.urllib import parse

from anitya import authentication
from anitya.db import ApiToken, models
from anitya.tests.base import DatabaseTestCase


class LoadUserFromRequestTests(DatabaseTestCase):
    """Tests for the :class:`anitya.authentication.SessionInterface`` class."""

    def setUp(self):
        super().setUp()
        self.app = self.flask_app.test_client()
        self.user = models.User(email="user@fedoraproject.org", username="user")
        self.session.add(self.user)

        self.api_token = ApiToken(user=self.user)
        self.session.add(self.api_token)
        self.session.commit()

    def test_success(self):
        """Assert that users can authenticate via the 'Authorization' header."""
        mock_request = mock.Mock()
        mock_request.headers = {"Authorization": "token " + self.api_token.token}
        user = authentication.load_user_from_request(mock_request)
        self.assertEqual(self.user, user)

    def test_no_token_in_db(self):
        """Assert that an invalid token results in a User of ``None``."""
        mock_request = mock.Mock()
        mock_request.headers = {"Authorization": "token " "myinvalidtoken"}
        self.assertEqual(None, authentication.load_user_from_request(mock_request))

    def test_no_header(self):
        """Assert that no user is authenticated when the header is absent."""
        mock_request = mock.Mock()
        mock_request.headers = {}
        self.assertEqual(None, authentication.load_user_from_request(mock_request))

    def test_unkown_auth_type(self):
        """Assert that unknown authentication types are rejected."""
        mock_request = mock.Mock(spec="werkzeug.wrappers.Request")
        mock_request.headers = {"Authorization": "Basic " + self.api_token.token}
        self.assertEqual(None, authentication.load_user_from_request(mock_request))


class LoadUserFromSessionTests(DatabaseTestCase):
    """Tests for the :func:`anitya.authentication.load_user_from_session`` functions."""

    def setUp(self):
        super().setUp()

        self.user = models.User(email="user@fedoraproject.org", username="user")
        self.session.add(self.user)
        self.session.commit()

    def test_success(self):
        """Assert users are loaded successfully when a valid ID is provided."""
        loaded_user = authentication.load_user_from_session(six.text_type(self.user.id))
        self.assertEqual(loaded_user, self.user)

    def test_missing_user(self):
        """Assert ``None`` is returned when there is no user with the given ID."""
        loaded_user = authentication.load_user_from_session(six.text_type(uuid.uuid4()))
        self.assertTrue(loaded_user is None)

    def test_incorrect_type(self):
        """Assert ``None`` is returned when the user ID isn't a UUID."""
        loaded_user = authentication.load_user_from_session("Not a UUID")
        self.assertTrue(loaded_user is None)


class RequireTokenTests(DatabaseTestCase):
    """Tests for the :func:`anitya.authentication.require_token` decorator."""

    def setUp(self):
        super().setUp()
        self.app = self.flask_app.test_client()
        self.user = models.User(email="user@fedoraproject.org", username="user")
        self.session.add(self.user)
        self.api_token = ApiToken(user=self.user)
        self.session.add(self.api_token)
        self.session.commit()

    @mock.patch("flask_login.current_user")
    def test_unauthenticated(self, mock_current_user):
        """Assert decorated functions return HTTP 401 when no user is logged in."""
        mock_current_user.is_authenticated = False
        error_details = {
            "error": "authentication_required",
            "error_description": "Authentication is required to access this API.",
        }
        expected_response = (error_details, 401, {"WWW-Authenticate": "Token"})

        @authentication.require_token
        def test_func():
            return "This should not happen!"

        self.assertEqual(expected_response, test_func())

    @mock.patch("flask_login.current_user")
    def test_authenticated(self, mock_current_user):
        """Assert decorated functions return the function's result when a user is logged in."""
        mock_current_user.is_authenticated = True

        @authentication.require_token
        def test_func():
            return "Carry on!"

        self.assertEqual("Carry on!", test_func())


class AuthTests(DatabaseTestCase):
    """Tests for the :func:`anitya.auth.login`."""

    def setUp(self):
        """Set up the Flask testing environnment"""
        super().setUp()
        self.client = self.flask_app.test_client()
        self.user = models.User(email="user@fedoraproject.org", username="user")
        self.session.add(self.user)
        self.session.commit()

    def test_login(self):
        """
        Test login function
        """
        output = self.client.get("/login/github")
        self.assertEqual(output.status_code, 302)
        parsed_url = parse.urlparse(output.location)
        self.assertEqual(
            self.flask_app.config.get("GITHUB_AUTHORIZE_URL"),
            "https://" + parsed_url.netloc + parsed_url.path,
        )

    def test_login_unknown_backend(self):
        """
        Return 404 when trying to login with unknown backend.
        """
        output = self.client.get("/login/warp")
        self.assertEqual(output.status_code, 404)

    @mock.patch("authlib.integrations.flask_client.OAuth.create_client")
    def test_auth_redirects_to_next_url_and_pops_session(self, mock_create_client):
        """Assert OAuth callback redirects to next_url and removes it from session."""
        mock_client = mock.Mock()
        mock_client.authorize_access_token.return_value = {"access_token": "tok"}
        mock_client.userinfo.return_value = {"preferred_username": "user"}
        mock_create_client.return_value = mock_client

        self.client.get("/login/?next=%2Fproject%2F1%2F")
        output = self.client.get("/auth/fedora")

        self.assertEqual(output.status_code, 302)
        self.assertEqual(output.headers["Location"], "/project/1/")
        with self.client.session_transaction() as sess:
            self.assertNotIn("next_url", sess)

    @mock.patch("authlib.integrations.flask_client.OAuth.create_client")
    def test_auth_without_next_url_in_session(self, mock_create_client):
        """Assert OAuth callback redirects to '/' if next_url is absent from session."""
        mock_client = mock.Mock()
        mock_client.authorize_access_token.return_value = {"access_token": "tok"}
        mock_client.userinfo.return_value = {"preferred_username": "user"}
        mock_create_client.return_value = mock_client

        output = self.client.get("/auth/fedora")

        self.assertEqual(output.status_code, 302)
        self.assertEqual(output.headers["Location"], "/")

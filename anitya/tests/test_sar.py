# -*- coding: utf-8 -*-
#
# Copyright © 2018  Red Hat, Inc.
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
anitya tests for GDPR SAR script.
"""

import json

import mock
import pytest

from anitya import sar
from anitya.db import models
from anitya.tests.base import DatabaseTestCase


class SARTests(DatabaseTestCase):
    """SAR script tests."""

    @pytest.fixture(autouse=True)
    def capsys(self, capsys):
        """Use capsys fixture as part of this class."""
        self.capsys = capsys

    @mock.patch.dict("os.environ", {"SAR_EMAIL": "user@fedoraproject.org"})
    def test_main_email(self):
        """
        Assert that correct user data are dumped when providing
        e-mail.
        """
        user = models.User(email="user@fedoraproject.org", username="user", active=True)

        self.session.add(user)

        user2 = models.User(email="user2@email.org", username="user2", active=True)

        self.session.add(user2)
        self.session.commit()

        exp = [
            {
                "id": str(user.id),
                "username": user.username,
                "email": user.email,
                "active": user.active,
            }
        ]

        sar.main()

        out, _ = self.capsys.readouterr()

        obs = json.loads(out)

        self.assertEqual(exp, obs)

    @mock.patch.dict("os.environ", {"SAR_USERNAME": "user"})
    def test_main_username(self):
        """
        Assert that correct user data are dumped when providing
        username.
        """
        user = models.User(email="user@fedoraproject.org", username="user", active=True)

        self.session.add(user)

        user2 = models.User(email="user2@email.org", username="user2", active=True)

        self.session.add(user2)
        self.session.commit()

        exp = [
            {
                "id": str(user.id),
                "username": user.username,
                "email": user.email,
                "active": user.active,
            }
        ]

        sar.main()

        out, _ = self.capsys.readouterr()

        obs = json.loads(out)

        self.assertEqual(exp, obs)

    def test_main_no_env_set(self):
        """
        Assert that correct user data are dumped when nothing is provided.
        """
        user = models.User(email="user@fedoraproject.org", username="user", active=True)

        self.session.add(user)

        user2 = models.User(email="user2@email.org", username="user2", active=True)

        self.session.add(user2)
        self.session.commit()

        sar.main()

        out, _ = self.capsys.readouterr()

        self.assertEqual("[]", out)

    @mock.patch.dict(
        "os.environ",
        {"SAR_EMAIL": "user@fedoraproject.org", "SAR_USERNAME": "user"},
    )
    def test_main_email_and_username_same_user(self):
        """Assert duplicate user entries are not dumped when both env vars match."""
        user = models.User(email="user@fedoraproject.org", username="user", active=True)
        self.session.add(user)
        self.session.commit()

        exp = [
            {
                "id": str(user.id),
                "username": user.username,
                "email": user.email,
                "active": user.active,
            }
        ]

        sar.main()

        out, _ = self.capsys.readouterr()
        obs = json.loads(out)
        self.assertEqual(exp, obs)

    @mock.patch.dict(
        "os.environ",
        {"SAR_EMAIL": "user@fedoraproject.org", "SAR_USERNAME": "user2"},
    )
    def test_main_email_and_username_different_users(self):
        """Assert distinct users matching email and username are both dumped."""
        user = models.User(email="user@fedoraproject.org", username="user", active=True)
        user2 = models.User(email="user2@email.org", username="user2", active=True)
        self.session.add_all([user, user2])
        self.session.commit()

        exp = [
            {
                "id": str(user.id),
                "username": user.username,
                "email": user.email,
                "active": user.active,
            },
            {
                "id": str(user2.id),
                "username": user2.username,
                "email": user2.email,
                "active": user2.active,
            },
        ]

        sar.main()

        out, _ = self.capsys.readouterr()
        obs = json.loads(out)
        self.assertEqual(exp, obs)

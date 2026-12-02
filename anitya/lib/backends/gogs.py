# -*- coding: utf-8 -*-
#
# Copyright © 2022 Erol Keskin <erolkeskin.dev@gmail.com>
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
"""Backend for projects hosted on Gogs instances."""

from urllib.parse import urlparse

from anitya.lib import utilities
from anitya.lib.backends import BaseBackend, get_versions_by_regex
from anitya.lib.exceptions import AnityaPluginException

REGEX = '<i class="tag icon"></i> (.*)</a>'


class GogsBackend(BaseBackend):
    """Backend for projects hosted on Gogs instances (e.g. notabug.org)."""

    name = "Gogs"
    default_version_scheme = "RPM"
    is_repo = True
    multi_host = True
    examples = [
        "https://notabug.org/libreboot/lbmk",
        "https://notabug.org/osboot/osbmk",
    ]

    @classmethod
    def _parse_url_parts(cls, url: str):
        """Parse and sanitize a Gogs URL into (scheme, host, path_parts)."""
        clean = url.strip().split("?")[0].split("#")[0].rstrip("/")
        if not clean:
            return "", "", []
        if "://" not in clean:
            clean = f"https://{clean}"
        parsed = urlparse(clean)
        parts = [p for p in parsed.path.strip("/").split("/") if p]
        return parsed.scheme, parsed.netloc, parts

    @classmethod
    def get_version_url(cls, project):
        """Method called to retrieve the url used to check for new version
        of the project provided, project that relies on the backend of this plugin.

        Args:
            project (:obj:`anitya.db.models.Project`): Project object whose backend
                corresponds to the current plugin.

        Returns:
            str: url used for version checking
        """
        raw_url = project.version_url or project.homepage or ""
        scheme, host, parts = cls._parse_url_parts(raw_url)
        if scheme not in ("http", "https") or not host or len(parts) < 2:
            return ""

        owner = parts[0]
        repo = utilities.remove_suffix(parts[1], ".git")
        if not repo:
            return ""

        return f"{scheme}://{host}/{owner}/{repo}/releases"

    @classmethod
    def get_versions(cls, project):
        """Method called to retrieve all the versions (that can be found)
        of the projects provided, project that relies on the backend of
        this plugin.

        Args:
            project (:obj:`anitya.db.models.Project`): Project object whose backend
                    corresponds to the current plugin.

        Returns:
            str: a list of all the possible releases found
        """
        url = cls.get_version_url(project)
        if not url:
            raise AnityaPluginException(
                f"Project {project.name} was incorrectly set up"
            )

        return get_versions_by_regex(url, REGEX, project, url.startswith("http://"))

    @classmethod
    def is_url_valid(cls, url: str) -> bool:
        """
        Used to recognize if the URL is valid for the backend.

        Attributes:
            url (str): URL to check

        Returns:
            True if the URL is valid or false.
        """
        clean = url.strip().lower()
        if not clean:
            return False
        if "://" not in clean:
            clean = f"https://{clean}"
        parsed = urlparse(clean)
        if parsed.scheme not in ("http", "https"):
            return False
        host = parsed.netloc.split(":")[0]
        return host in ("notabug.org", "www.notabug.org")

    @classmethod
    def parse_url(cls, url: str) -> dict:
        """
        Parse url to obtain project related data.

        Attributes:
            url (str): URL to check

        Returns:
            Dictionary containing project related data.
        """
        _, host, parts = cls._parse_url_parts(url)
        if not host:
            return {
                "name": "",
                "homepage": "",
                "backend": cls.name,
                "version_url": "",
                "version_scheme": cls.default_version_scheme,
            }

        if len(parts) >= 2:
            owner = parts[0]
            repo = utilities.remove_suffix(parts[1], ".git")
            name = repo
            homepage = (
                f"https://{host}/{owner}/{repo}" if repo else f"https://{host}/{owner}"
            )
        else:
            name = ""
            homepage = (
                f"https://{host}/{'/'.join(parts)}" if parts else f"https://{host}"
            )

        return {
            "name": name,
            "homepage": homepage,
            "backend": cls.name,
            "version_url": homepage,
            "version_scheme": cls.default_version_scheme,
        }

    @classmethod
    def check_feed(cls):  # pragma: no cover
        """Method called to retrieve the latest uploads to a given backend,
        via, for example, RSS or an API.

        Not Supported

        Returns:
            :obj:`list`: A list of 4-tuples, containing the project name, homepage, the
            backend, and the version.

        Raises:
             NotImplementedError: If backend does not
                support batch updates.

        """
        raise NotImplementedError()

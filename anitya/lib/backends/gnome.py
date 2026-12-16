# -*- coding: utf-8 -*-

"""
(c) 2014-2020 - Copyright Red Hat Inc

Authors:
  Pierre-Yves Chibon <pingou@pingoured.fr>
  Michal Konecny <mkonecny@redhat.com>

"""

import logging
import re
from urllib.parse import urlparse

from anitya.lib.backends import BaseBackend, get_versions_by_regex
from anitya.lib.exceptions import AnityaPluginException

REGEX = 'href="([0-9][0-9.]*)/"'


_log = logging.getLogger(__name__)


def use_gnome_cache_json(project):
    """Try retrieving the specified project's versions using the cache.json
    file if there is one.
    """
    output = []
    url = GnomeBackend.get_version_url(project) + "cache.json"
    req = BaseBackend.call_url(url)
    if req.status_code != 200:
        raise AnityaPluginException(
            f"{project.name}: Server responded with status "
            f'"{req.status_code}": "{req.reason}"'
        )
    data = req.json()
    for item in data:
        if (
            isinstance(item, dict)
            and project.name in item
            and isinstance(item[project.name], list)
        ):
            output = item[project.name]

    # Filter retrieved versions
    filtered_versions = BaseBackend.filter_versions(output, project.version_filter)
    return filtered_versions


def use_gnome_regex(project):
    """Try retrieving the specified project's versions a regular expression."""
    output = []
    url = GnomeBackend.get_version_url(project)
    output = get_versions_by_regex(url, REGEX, project)
    return output


class GnomeBackend(BaseBackend):
    """Backend for projects hosted by the GNOME project on download.gnome.org."""

    name = "GNOME"
    default_version_scheme = "RPM"
    examples = [
        "https://download.gnome.org/sources/control-center/",
        "https://download.gnome.org/sources/evolution-caldav/",
    ]

    @classmethod
    def get_version_url(cls, project):
        """Method called to retrieve the url used to check for new version
        of the project provided, project that relies on the backend of this plugin.

        Attributes:
            project (:obj:`anitya.db.models.Project`): Project object whose backend
                corresponds to the current plugin.

        Returns:
            str: url used for version checking
        """
        url = f"https://download.gnome.org/sources/{project.name}/"  # noqa: E231

        return url

    @classmethod
    def get_versions(cls, project):
        """Method called to retrieve all the versions (that can be found)
        of the projects provided, project that relies on the backend of
        this plugin.

        :arg Project project: a :class:`anitya.db.models.Project` object whose backend
            corresponds to the current plugin.
        :return: a list of all the possible releases found
        :return type: list
        :raise AnityaPluginException: a
            :class:`anitya.lib.exceptions.AnityaPluginException` exception
            when the versions cannot be retrieved correctly

        """

        output = []
        try:
            # First try to get the version by using the cache.json file
            output = use_gnome_cache_json(project)
        except Exception as err:
            _log.exception(err)
            output = use_gnome_regex(project)

        return output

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
        return host == "download.gnome.org"

    @classmethod
    def parse_url(cls, url: str) -> dict:
        """
        Parse url to obtain project related data.

        Attributes:
            url (str): URL to check

        Returns:
            Dictionary containing project related data.
        """
        clean_url = url.strip().split("?")[0].split("#")[0].rstrip("/")
        if not clean_url:
            return {
                "name": "",
                "homepage": "",
                "backend": cls.name,
                "version_url": "",
                "version_scheme": cls.default_version_scheme,
            }

        if "://" in clean_url or clean_url.startswith("sources/"):
            parsed = urlparse(clean_url)
        else:
            parsed = urlparse(f"https://{clean_url}")

        path = parsed.path
        if "/sources/" in path:
            subpath = path.split("/sources/", 1)[1]
        elif path.startswith("sources/"):
            subpath = path.split("sources/", 1)[1]
        else:
            subpath = ""

        parts = [p for p in subpath.split("/") if p]
        name = parts[0] if parts else ""
        for ext in (".tar.xz", ".tar.gz", ".tar.bz2", ".tar", ".tgz", ".zip"):
            if name.endswith(ext):
                name = name[: -len(ext)]
                name = re.sub(
                    r"-\d+(?:\.\d+)*(?:[-._~]?(?:alpha|beta|rc)\d*(?:\.\d+)*)?$",
                    "",
                    name,
                    flags=re.IGNORECASE,
                )
                break

        if not name:
            homepage = parsed.geturl()
            return {
                "name": "",
                "homepage": homepage,
                "backend": cls.name,
                "version_url": homepage,
                "version_scheme": cls.default_version_scheme,
            }

        homepage = f"https://download.gnome.org/sources/{name}/"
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

# -*- coding: utf-8 -*-

"""
(c) 2014-2020 - Copyright Red Hat Inc

Authors:
  Pierre-Yves Chibon <pingou@pingoured.fr>
  Ralph Bean <rbean@redhat.com>
  Michal Konecny <mkonecny@redhat.com>

"""

import logging
from urllib.parse import urlparse

from anitya.lib.backends import BaseBackend
from anitya.lib.exceptions import AnityaPluginException

_log = logging.getLogger(__name__)


class RubygemsBackend(BaseBackend):
    """The backend class for projects hosted on rubygems.org."""

    name = "Rubygems"
    default_version_scheme = "Semantic"
    examples = ["https://rubygems.org/gems/aa", "https://rubygems.org/gems/bio"]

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
        url = f"https://rubygems.org/api/v1/versions/{project.name}/latest.json"  # noqa: E231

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
        url = cls.get_version_url(project)

        last_change = project.get_time_last_created_version()
        try:
            req = cls.call_url(url, last_change=last_change)
        except Exception as exc:  # pragma: no cover
            raise AnityaPluginException(f"Could not contact {url}") from exc

        # Not modified
        if req.status_code == 304:
            return []

        if req.status_code != 200:
            raise AnityaPluginException(
                f"{project.name}: Server responded with status "
                f'"{req.status_code}": "{req.reason}"'
            )

        try:
            data = req.json()
        except Exception as exc:  # pragma: no cover
            raise AnityaPluginException(f"No JSON returned by {url}") from exc

        if data["version"] == "unknown":
            raise AnityaPluginException(
                f"Project or version unknown at {url}"
            )  # pragma: no cover

        # Filter retrieved versions
        filtered_versions = cls.filter_versions(
            [data["version"]], project.version_filter
        )
        return filtered_versions

    @classmethod
    def is_url_valid(cls, url: str) -> bool:
        """
        Used to recognize if the URL is valid for the backend.

        Attributes:
            url (str): URL to check

        Returns:
            True if the URL is valid or false.
        """
        clean = (url or "").strip()
        if not clean:
            return False
        if "://" not in clean:
            clean = f"https://{clean}"
        parsed = urlparse(clean)
        return parsed.hostname in ("rubygems.org", "www.rubygems.org")

    @classmethod
    def parse_url(cls, url: str) -> dict:
        """
        Parse url to obtain project related data.

        Attributes:
            url (str): URL to check

        Returns:
            Dictionary containing project related data.
        """
        clean_url = url if "://" in url else f"https://{url}"
        parsed = urlparse(clean_url)
        path = parsed.path.strip("/")
        parts = [p for p in path.split("/") if p]

        name = None
        if "gems" in parts:
            idx = parts.index("gems")
            if len(parts) > idx + 1:
                name = parts[idx + 1]
        elif len(parts) == 1:
            name = parts[0]

        if not name:
            name = ""
            homepage = "https://rubygems.org/"
        else:
            homepage = f"https://rubygems.org/gems/{name}"
        version_url = homepage
        version_scheme = cls.default_version_scheme
        backend = cls.name
        return {
            "name": name,
            "homepage": homepage,
            "backend": backend,
            "version_url": version_url,
            "version_scheme": version_scheme,
        }

    @classmethod
    def check_feed(cls):
        """Return a generator over the latest 50 uploads to rubygems.org

        by querying the JSON API.
        """

        url = "https://rubygems.org/api/v1/activity/just_updated.json"

        try:
            response = cls.call_url(url)
        except Exception as exc:  # pragma: no cover
            raise AnityaPluginException(f"Could not contact {url}") from exc

        if response.status_code != 200:
            raise AnityaPluginException(
                f"Failed to download from {url}: {response.status_code} "
                f"{response.reason}"
            )

        try:
            data = response.json()
        except Exception as exc:  # pragma: no cover
            raise AnityaPluginException(f"No JSON returned by {url}") from exc

        if not isinstance(data, list):
            _log.warning("Unexpected response format from %s: expected list", url)
            return

        for item in data:
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            version = item.get("version")
            if not name or not version:
                continue
            homepage = f"https://rubygems.org/gems/{name}"  # noqa: E231
            yield name, homepage, cls.name, version

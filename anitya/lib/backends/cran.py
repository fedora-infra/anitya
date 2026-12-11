# -*- coding: utf-8 -*-
# This file is part of the Anitya project.
# Copyright (C) 2018 Elliott Sales de Andrade <quantum.analyst@gmail.com>
# Copyright (C) 2020 Michal Konecny <mkonecny@redhat.com>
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
# Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA

"""
A backend for the R package host, `CRAN <https://cran.r-project.org/>`_.

CRAN does not provide a specific API, so this uses the `MetaCRAN <https://www.r-pkg.org/>`_
JSON API instead:

  * An HTTP GET request to ``https://crandb.r-pkg.org/{name}`` returns information about the `latest
    version of the package <https://github.com/metacran/crandb#pkg-latest-version-of-a-package>`_.
    We read the ``Version`` key from this response.
  * An HTTP GET request to ``https://crandb.r-pkg.org/{name}/all`` returns information about `all
    versions <https://github.com/metacran/crandb#pkgall-all-versions-of-a-package>`_. The
    ``versions`` key in the response contains a dictionary keyed by version and with values
    corresponding to the previous request above.
  * An HTTP GET request to ``https://crandb.r-pkg.org/-/pkgreleases?descending=true&limit=50``
    returns information on `all package releases
    <https://github.com/metacran/crandb#-pkgreleases-package-releases>`_, in order of release.
    The response is a list of dictionaries with the ``package`` key containing the same results as
    the first request above.
"""

import json
import logging
from urllib.parse import urlparse

import requests

from anitya.lib.backends import BaseBackend
from anitya.lib.exceptions import AnityaPluginException

_log = logging.getLogger(__name__)


class CranBackend(BaseBackend):
    """The backend class for projects hosted on CRAN."""

    name = "CRAN (R)"
    default_version_scheme = "RPM"
    examples = [
        "https://cran.r-project.org/web/packages/tidyverse/",
        "https://cran.r-project.org/web/packages/devtools/",
    ]

    @classmethod
    def get_version(cls, project):
        """
        Retrieve the latest version of the provided project from this backend.

        Args:
            project (anitya.db.models.Project): The CRAN project to retrieve the version for.

        Returns:
            str: The latest version found upstream.

        Raises:
            AnityaPluginException: If the URL was unreachable or the response was in an unexpected
                format.

        """
        url = f"https://crandb.r-pkg.org/{project.name}"  # noqa: E231

        last_change = project.get_time_last_created_version()
        try:
            response = cls.call_url(url, last_change=last_change)
        except requests.RequestException as e:  # pragma: no cover
            raise AnityaPluginException(f"Could not contact {url}: {str(e)}") from e

        if response.status_code != 200:
            # Not modified
            if response.status_code == 304:
                return None
            raise AnityaPluginException(
                f"Failed to download from {url}: {response.status_code} "
                f"{response.reason}"
            )

        try:
            data = response.json()
        except json.JSONDecodeError as e:  # pragma: no cover
            raise AnityaPluginException(f"No JSON returned by {url}") from e

        if "error" in data or "Version" not in data:  # pragma: no cover
            raise AnityaPluginException(f"No versions found at {url}")

        return data["Version"]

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
        url = f"https://crandb.r-pkg.org/{project.name}/all"  # noqa: E231

        return url

    @classmethod
    def get_versions(cls, project):
        """
        Retrieve all the versions (that can be found) of the provided project from this backend.

        Args:
            project (anitya.db.models.Project): The project to retrieve the versions for.

        Returns:
            List[str]: All the possible versions found.

        Raises:
            AnityaPluginException: If the URL was unreachable or the response was in an unexpected
                format.

        """
        url = cls.get_version_url(project)
        last_change = project.get_time_last_created_version()

        try:
            response = cls.call_url(url, last_change=last_change)
        except requests.RequestException as e:  # pragma: no cover
            raise AnityaPluginException(f"Could not contact {url}: {str(e)}") from e

        if response.status_code != 200:
            # Not modified
            if response.status_code == 304:
                return []
            raise AnityaPluginException(
                f"Failed to download from {url}: {response.status_code} "
                f"{response.reason}"
            )

        try:
            data = response.json()
        except json.JSONDecodeError as e:  # pragma: no cover
            raise AnityaPluginException(f"No JSON returned by {url}") from e

        if "error" in data or "versions" not in data:  # pragma: no cover
            raise AnityaPluginException(f"No versions found at {url}")

        filtered_versions = cls.filter_versions(
            list(data["versions"].keys()), project.version_filter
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
        if not url.lower().startswith(("http://", "https://")):
            url = f"https://{url}"
        parsed = urlparse(url)
        return parsed.hostname == "cran.r-project.org"

    @classmethod
    def parse_url(cls, url: str) -> dict:
        """
        Parse url to obtain project related data.

        Attributes:
            url (str): URL to check

        Returns:
            Dictionary containing project related data.
        """
        clean_url = url.split("?")[0].split("#")[0].rstrip("/")
        if clean_url.endswith("/index.html"):
            clean_url = clean_url[:-11]

        if "package=" in clean_url:
            path = clean_url.split("package=")[-1].strip("/")
            name = path.split("/")[0] if path else None
        elif "/web/packages/" in clean_url:
            path = clean_url.split("/web/packages/")[-1].strip("/")
            name = path.split("/")[0] if path else None
        else:
            parsed = urlparse(
                clean_url if "://" in clean_url else f"https://{clean_url}"
            )
            parts = [p for p in parsed.path.strip("/").split("/") if p]
            name = parts[-1] if parts else None

        if not name or name in ("cran.r-project.org", "web", "packages"):
            name = ""

        if name:
            homepage = f"https://cran.r-project.org/web/packages/{name}/"
        else:
            homepage = "https://cran.r-project.org/"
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
        """
        Query the MetaCRAN JSON API for the latest 50 uploads to CRAN.

        Yields:
            Tuple[str, str, str, str]: Tuple of:

                * The name of the project.
                * The homepage of the project.
                * This backend's name.
                * The version of the project.

        Raises:
            AnityaPluginException: If the URL was unreachable or the response was in an unexpected
                format.
        """

        url = "https://crandb.r-pkg.org/-/pkgreleases?descending=true&limit=50"

        try:
            response = cls.call_url(url)
        except requests.RequestException as e:  # pragma: no cover
            raise AnityaPluginException(f"Could not contact {url}: {str(e)}") from e

        if response.status_code != 200:  # pragma: no cover
            raise AnityaPluginException(
                f"Failed to download from {url}: {response.status_code} "
                f"{response.reason}"
            )

        try:
            data = response.json()
        except json.JSONDecodeError as err:  # pragma: no cover
            raise AnityaPluginException(f"No JSON returned by {url}") from err

        if not isinstance(data, list):
            _log.warning("Unexpected response format from %s: expected list", url)
            return

        for item in data:
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            package = item.get("package")
            if not name or not isinstance(package, dict):
                continue
            version = package.get("Version")
            if not version:
                continue
            homepage = (
                package.get("URL") or f"https://cran.r-project.org/web/packages/{name}"
            )
            yield name, homepage, cls.name, version

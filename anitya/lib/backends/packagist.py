# -*- coding: utf-8 -*-

"""
(c) 2014-2020 - Copyright Red Hat Inc

Authors:
  Pierre-Yves Chibon <pingou@pingoured.fr>
  Michal Konecny <mkonecny@redhat.com>

"""

from urllib.parse import urlparse

from sqlalchemy import func

from anitya.lib import utilities
from anitya.lib.backends import BaseBackend
from anitya.lib.exceptions import AnityaPluginException


class PackagistBackend(BaseBackend):
    """The custom class for projects hosted on packagist.org.

    This backend allows to specify a version_url that will be used to
    retrieve the version information.
    """

    name = "Packagist"
    default_version_scheme = "RPM"
    examples = [
        "https://packagist.org/packages/phpunit/php-code-coverage",
        "https://packagist.org/packages/phpunit/php-timer",
        "https://packagist.org/packages/<owner or group>/<project-name>",
    ]

    @classmethod
    def _clean_path_parts(cls, path: str):
        """Strip Packagist prefixes, subpaths, and extensions into path segments."""
        clean = path.strip("/")
        if clean == "packages":
            return []
        if clean.startswith("packages/"):
            clean = clean[len("packages/") :]

        for subpath in (
            "/stats",
            "/dependents",
            "/suggesters",
            "/security-advisories",
            "/abandonments",
        ):
            if subpath in clean:
                clean = clean.split(subpath)[0].rstrip("/")

        clean = utilities.remove_suffix(clean.rstrip("/"), ".json")
        clean = utilities.remove_suffix(clean, ".git")
        return [p for p in clean.split("/") if p]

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
        vendor = ""
        if project.version_url:
            raw = project.version_url.strip()
            if "://" in raw or raw.lower().startswith(
                ("packagist.org/", "www.packagist.org/")
            ):
                if not cls.is_url_valid(raw):
                    return ""
                parsed = urlparse(raw if "://" in raw else f"https://{raw}")
                parts = cls._clean_path_parts(parsed.path)
                vendor = parts[0] if parts else ""
            else:
                clean = raw.split("?")[0].split("#")[0].strip("/")
                vendor = clean.split("/")[0] if clean else ""
        elif project.homepage:
            raw = project.homepage.strip()
            if cls.is_url_valid(raw):
                parsed = urlparse(raw if "://" in raw else f"https://{raw}")
                parts = cls._clean_path_parts(parsed.path)
                vendor = parts[0] if parts else ""

        if vendor and project.name:
            name = project.name.strip("/")
            url_template = "https://packagist.org/packages/%(user)s/%(name)s.json"
            return url_template % {"name": name, "user": vendor}

        return ""

    @classmethod
    def check_duplicate(cls, session, project):
        """Check for duplicate Packagist projects by vendor (version_url) and name."""
        if not project.name or not project.version_url:
            return None
        from anitya.db import models

        return (
            cls._base_query(session, project)
            .filter(
                func.lower(models.Project.name) == project.name.strip().lower(),
                func.lower(models.Project.version_url)
                == project.version_url.strip().lower(),
            )
            .first()
        )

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
        if not url:
            raise AnityaPluginException(
                f"Project {project.name} is not correctly set up."
            )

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

        if "package" in data and "versions" in data["package"]:
            # Filter retrieved versions
            filtered_versions = cls.filter_versions(
                sorted(data["package"]["versions"].keys()), project.version_filter
            )

            return filtered_versions
        elif "status" in data and data["status"] == "error" and "message" in data:
            raise AnityaPluginException(data["message"])
        else:
            raise AnityaPluginException(f"Invalid JSON returned by {url}")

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
        return parsed.hostname in ("packagist.org", "www.packagist.org")

    @classmethod
    def parse_url(cls, url: str) -> dict:
        """
        Parse url to obtain project related data.

        Attributes:
            url (str): URL to check

        Returns:
            Dictionary containing project related data.
        """
        clean_url = url.strip()
        parsed = urlparse(clean_url if "://" in clean_url else f"https://{clean_url}")
        parts = cls._clean_path_parts(parsed.path)

        if len(parts) >= 2:
            vendor = parts[0]
            name = parts[1]
            homepage = f"https://packagist.org/packages/{vendor}/{name}"
            version_url = vendor
        else:
            name = ""
            homepage = "https://packagist.org/"
            version_url = ""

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
    def check_feed(cls):  # pragma: no cover
        """Method called to retrieve the latest uploads to a given backend,
        via, for example, RSS or an API.

        Not all backends may support this.  It can be used to look for updates
        much more quickly than scanning all known projects.

        Returns:
            :obj:`list`: A list of 4-tuples, containing the project name, homepage, the
            backend, and the version.

        Raises:
            AnityaPluginException: A
                :obj:`anitya.lib.exceptions.AnityaPluginException` exception
                when the versions cannot be retrieved correctly
            NotImplementedError: If backend does not
                support batch updates.

        """
        raise NotImplementedError()

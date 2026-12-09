# -*- coding: utf-8 -*-

"""
(c) 2015-2016 - Copyright Vivek Anand

Authors:
  Vivek Anand <vivekanand1101@gmail.com>

"""

from urllib.parse import urlparse

from anitya.lib import utilities
from anitya.lib.backends import BaseBackend
from anitya.lib.exceptions import AnityaPluginException


class BitBucketBackend(BaseBackend):
    """The custom class for projects hosted on bitbucket.org

    This backend retrieves version information using the Bitbucket API.
    """

    name = "BitBucket"
    default_version_scheme = "RPM"
    is_repo = True
    examples = [
        "https://bitbucket.org/zzzeek/sqlalchemy",
        "https://bitbucket.org/cherrypy/cherrypy",
    ]

    @classmethod
    def _clean_path(cls, path: str) -> str:
        """Extract normalized owner/repo from a Bitbucket path string."""
        clean = path.strip("/")
        for subpath in (
            "/downloads",
            "/src",
            "/commits",
            "/branches",
            "/pull-requests",
            "/issues",
            "/wiki",
            "/activity",
            "/jira",
            "/addon",
        ):
            if subpath in clean:
                clean = clean.split(subpath)[0].rstrip("/")
        clean = utilities.remove_suffix(clean.rstrip("/"), ".git")
        parts = [p for p in clean.split("/") if p]
        if len(parts) >= 2:
            return f"{parts[0]}/{parts[1]}"
        return ""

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
        repo = ""
        if project.version_url:
            raw = project.version_url.strip()
            if "://" in raw or raw.startswith(("bitbucket.org/", "www.bitbucket.org/")):
                if not cls.is_url_valid(raw):
                    return ""
                parsed = urlparse(raw if "://" in raw else f"https://{raw}")
                repo = cls._clean_path(parsed.path)
            else:
                clean = raw.split("?")[0].split("#")[0]
                repo = cls._clean_path(clean)
        elif project.homepage:
            raw = project.homepage.strip()
            if not cls.is_url_valid(raw):
                return ""
            parsed = urlparse(raw if "://" in raw else f"https://{raw}")
            repo = cls._clean_path(parsed.path)

        if repo:
            # Use the official Bitbucket REST API v2.0 endpoint for tags
            return (
                "https://api.bitbucket.org/2.0/repositories/"
                f"{repo}/refs/tags?sort=-target.date"
            )

        return ""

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
                f"Project {project.name} was incorrectly set up."
            )

        last_change = project.get_time_last_created_version()
        try:
            # Fetch data from the Bitbucket API
            req = cls.call_url(url, last_change=last_change)
            if req.status_code == 304:
                return []
            req.raise_for_status()
            data = req.json()

            versions = []
            # Bitbucket API returns a paginated list inside the "values" key
            if "values" in data:
                for tag in data["values"]:
                    if "name" in tag:
                        versions.append(tag["name"])

            return cls.filter_versions(versions, project.version_filter)

        except Exception as e:
            raise AnityaPluginException(
                f"Could not retrieve versions from Bitbucket API: {e}"
            )

    @classmethod
    def is_url_valid(cls, url: str) -> bool:
        """
        Used to recognize if the URL is valid for the backend.

        Attributes:
            url (str): URL to check

        Returns:
            True if the URL is valid or false.
        """
        if not url.startswith(("http://", "https://")):
            url = f"https://{url}"
        parsed = urlparse(url)
        return parsed.hostname in ("bitbucket.org", "www.bitbucket.org")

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
        repo_path = cls._clean_path(parsed.path)

        if repo_path:
            _, name = repo_path.split("/")
            homepage = f"https://bitbucket.org/{repo_path}"
            version_url = repo_path
        else:
            name = ""
            homepage = "https://bitbucket.org/"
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

        Not Supported

        Returns:
            :obj:`list`: A list of 4-tuples, containing the project name, homepage, the
            backend, and the version.

        Raises:
             NotImplementedError: If backend does not
                support batch updates.

        """
        raise NotImplementedError()

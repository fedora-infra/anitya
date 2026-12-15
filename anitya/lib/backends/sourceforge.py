# -*- coding: utf-8 -*-

"""
(c) 2014 - Copyright Red Hat Inc

Authors:
  Pierre-Yves Chibon <pingou@pingoured.fr>

"""

import re
from urllib.parse import urlparse

from anitya.lib.backends import REGEX, BaseBackend, get_versions_by_regex


class SourceforgeBackend(BaseBackend):
    """The custom class for projects hosted on sourceforge.net.

    This backend allows to specify a version_url and a regex that will
    be used to retrieve the version information.
    """

    name = "Sourceforge"
    default_version_scheme = "RPM"
    check_name_or_url = True
    examples = [
        "https://sourceforge.net/projects/filezilla/",
        "https://sourceforge.net/projects/file-folder-ren/",
    ]

    @classmethod
    def _extract_project_name(cls, path: str) -> str:
        """Extract normalized project name from a SourceForge URL path."""
        clean = path.strip("/")
        if clean == "projects":
            clean = ""
        elif clean.startswith("projects/"):
            clean = clean[len("projects/") :]

        for subpath in (
            "/files",
            "/reviews",
            "/support",
            "/directory",
            "/develop",
            "/news",
        ):
            if subpath in clean:
                clean = clean.split(subpath)[0].rstrip("/")

        parts = [p for p in clean.split("/") if p]
        return parts[0] if parts else ""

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
        url_template = "https://sourceforge.net/projects/%(name)s/rss"
        name = ""
        if project.version_url:
            raw = project.version_url.strip()
            if "://" in raw or raw.lower().startswith(
                ("sourceforge.net/", "www.sourceforge.net/")
            ):
                if not cls.is_url_valid(raw):
                    return ""
                parsed = urlparse(raw if "://" in raw else f"https://{raw}")
                name = cls._extract_project_name(parsed.path)
            else:
                clean = raw.split("?")[0].split("#")[0]
                name = cls._extract_project_name(clean)
        elif project.name:
            name = project.name.strip("/")

        if not name:
            return ""

        return url_template % {"name": name.replace("+", r"\+")}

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
        regex = REGEX % {"name": re.escape(project.name)}

        return get_versions_by_regex(url, regex, project)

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
        if parsed.hostname not in ("sourceforge.net", "www.sourceforge.net"):
            return False
        path = parsed.path.lower()
        return path == "/projects" or path.startswith("/projects/")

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
        name = cls._extract_project_name(parsed.path)

        if name:
            homepage = f"https://sourceforge.net/projects/{name}/"
            version_url = name
        else:
            homepage = "https://sourceforge.net/"
            version_url = ""

        return {
            "name": name,
            "homepage": homepage,
            "backend": cls.name,
            "version_url": version_url,
            "version_scheme": cls.default_version_scheme,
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

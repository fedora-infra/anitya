# -*- coding: utf-8 -*-

"""
(c) 2014 - Copyright Red Hat Inc

Authors:
  Pierre-Yves Chibon <pingou@pingoured.fr>

"""

from urllib.parse import urlparse

from anitya.lib.backends import BaseBackend, get_versions_by_regex

REGEX = '<a href="/projects/[^/]*/releases/[0-9]*">([^<]*)</a>'


class FreshmeatBackend(BaseBackend):
    """The custom class for projects hosted on freshmeat.net.

    This backend allows to specify a version_url and a regex that will
    be used to retrieve the version information.
    """

    name = "Freshmeat"
    examples = [
        "https://freecode.com/projects/atmail",
        "https://freecode.com/projects/awstats",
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
        url_template = "http://freshmeat.net/projects/%(name)s"

        url = url_template % {"name": project.name}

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

        return get_versions_by_regex(url, REGEX, project)

    @classmethod
    def is_url_valid(cls, url: str) -> bool:
        """
        Used to recognize if the URL is valid for the backend.

        Attributes:
            url (str): URL to check

        Returns:
            True if the URL is valid or false.
        """
        if not url:
            return False
        parsed = urlparse(url if "://" in url else f"https://{url}")
        return parsed.scheme in ("http", "https") and parsed.hostname in (
            "freecode.com",
            "www.freecode.com",
            "freshmeat.net",
            "www.freshmeat.net",
        )

    @classmethod
    def parse_url(cls, url: str) -> dict:
        """
        Parse url to obtain project related data.

        Attributes:
            url (str): URL to check

        Returns:
            Dictionary containing project related data.
        """
        parsed = urlparse(url if "://" in url else f"https://{url}")
        parts = [p for p in parsed.path.strip("/").split("/") if p]
        host = parsed.hostname or "freecode.com"
        scheme = parsed.scheme if parsed.scheme in ("http", "https") else "https"

        if len(parts) >= 2 and parts[0] == "projects":
            name = parts[1]
            homepage = f"{scheme}://{host}/projects/{name}"
        else:
            name = ""
            homepage = f"{scheme}://{host}/"

        return {
            "name": name,
            "homepage": homepage,
            "backend": cls.name,
            "version_url": "",
            "version_scheme": cls.default_version_scheme,
        }

    @classmethod
    def check_feed(cls):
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

# -*- coding: utf-8 -*-

"""
(c) 2014 - Copyright Red Hat Inc

Authors:
  Pierre-Yves Chibon <pingou@pingoured.fr>

"""

from urllib.parse import urlparse

from anitya.lib.backends import REGEX, BaseBackend, get_versions_by_regex


class LaunchpadBackend(BaseBackend):
    """The backend class for projects hosted on launchpad.net."""

    name = "Launchpad"
    default_version_scheme = "RPM"
    examples = ["https://launchpad.net/terminator/", "https://launchpad.net/exaile"]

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
        version_url = (project.version_url or "").strip()
        if version_url:
            if "/" not in version_url and "." not in version_url:
                launchpad_name = version_url
            else:
                launchpad_name = cls.parse_url(version_url)["name"] or project.name
        else:
            launchpad_name = project.name

        return f"https://launchpad.net/{launchpad_name}/+download"  # noqa: E231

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

        regex = REGEX % {"name": project.name}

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
        if not url.startswith(("http://", "https://")):
            url = f"https://{url}"
        parsed = urlparse(url)
        return parsed.hostname in ("launchpad.net", "www.launchpad.net")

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

        for subpath in (
            "+download",
            "+milestones",
            "+announcements",
            "+series",
        ):
            if subpath in parts:
                parts = parts[: parts.index(subpath)]

        name = parts[0] if parts else None
        if not name or name.startswith("+"):
            name = ""
            homepage = "https://launchpad.net/"
        else:
            homepage = f"https://launchpad.net/{name}/"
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

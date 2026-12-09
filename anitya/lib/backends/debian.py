# -*- coding: utf-8 -*-

"""
(c) 2014 - Copyright Red Hat Inc

Authors:
  Pierre-Yves Chibon <pingou@pingoured.fr>

"""

import re
from urllib.parse import urlparse

from anitya.lib.backends import BaseBackend, get_versions_by_regex
from anitya.lib.exceptions import AnityaPluginException

# Debian packagers upload the original source tarball in the format
# <name>_<version>.orig.<compression format>. So, for example,
# reprepro_4.13.1.orig.tar.gz.
DEBIAN_REGEX = (
    r"(?i)%(name)s(?:[-_]?(?:minsrc|src|source))?[-_]([^-/_\s]+?)(?:[-_]"
    r"(?:minsrc|src|source|asc))?\.(?:orig\.)?(?:tar|t[bglx]z|tbz2|zip)"
)


class DebianBackend(BaseBackend):
    """The custom class for projects hosted on ftp.debian.org.

    This backend allows to specify a version_url and a regex that will
    be used to retrieve the version information.
    """

    name = "Debian project"
    default_version_scheme = "RPM"
    examples = [
        "https://ftp.debian.org/debian/pool/main/q/qpdf/",
        "https://ftp.debian.org/debian/pool/main/g/guake/",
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
        name = (project.name or "").strip()
        if not name:
            raise AnityaPluginException(
                f"Project {project.name!r} has an empty name for Debian backend."
            )
        if name.startswith("lib"):
            short = name[:4]
        else:
            short = name[0]

        return f"http://ftp.debian.org/debian/pool/main/{short}/{name}/"  # noqa: E231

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
        regex = DEBIAN_REGEX % {"name": project.name}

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
        return parsed.hostname == "ftp.debian.org"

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
        archive_re = (
            r"/[^/]+(?:\.orig)?\."
            r"(?:tar\.[bglx]z|tar\.gz|tar\.bz2|tar\.xz|tar|t[bglx]z|tbz2|zip|dsc|"
            r"diff\.gz|debian\.tar\.[gx]z)$"
        )
        clean_url = re.sub(archive_re, "", clean_url)
        clean_url = clean_url.rstrip("/")

        section = "main"
        if "/pool/" in clean_url or clean_url.endswith("/pool"):
            path = clean_url.split("/pool")[-1].strip("/")
            parts = [p for p in path.split("/") if p]
            if len(parts) >= 2:
                section = parts[0]
                name = parts[-1]
            elif parts:
                name = parts[0]
            else:
                name = ""
        else:
            name = clean_url.split("/")[-1] if clean_url else ""

        if name.startswith("lib"):
            short = name[:4]
        elif name:
            short = name[0]
        else:
            short = ""

        if short and name:
            homepage = f"http://ftp.debian.org/debian/pool/{section}/{short}/{name}/"
        else:
            homepage = f"http://ftp.debian.org/debian/pool/{section}/"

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

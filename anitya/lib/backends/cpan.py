# -*- coding: utf-8 -*-

"""
(c) 2014-2016 - Copyright Red Hat Inc

Authors:
  Pierre-Yves Chibon <pingou@pingoured.fr>
  Ralph Bean <rbean@redhat.com>

"""

import logging
import re
from urllib.parse import urlparse

from defusedxml import ElementTree as ET

from anitya.lib.backends import REGEX, BaseBackend, get_versions_by_regex
from anitya.lib.exceptions import AnityaPluginException

_log = logging.getLogger(__name__)


class CpanBackend(BaseBackend):
    """The custom class for projects hosted on CPAN.

    This backend allows to specify a version_url and a regex that will
    be used to retrieve the version information.
    """

    name = "CPAN (perl)"
    default_version_scheme = "RPM"
    examples = [
        "https://metacpan.org/dist/Net-Whois-Raw/",
        "https://metacpan.org/dist/SOAP/",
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
        url = f"https://metacpan.org/dist/{project.name}/"  # noqa: E231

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
        clean = url.lower()
        if not clean.startswith(("http://", "https://")):
            clean = f"https://{clean}"
        parsed = urlparse(clean)
        host = parsed.netloc.split(":")[0]
        return host in (
            "metacpan.org",
            "www.metacpan.org",
            "cpan.org",
            "www.cpan.org",
            "search.cpan.org",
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
        clean_url = url.strip().split("?")[0].split("#")[0].rstrip("/")
        if not clean_url:
            return {
                "name": "",
                "homepage": "",
                "backend": cls.name,
                "version_url": "",
                "version_scheme": cls.default_version_scheme,
            }

        parsed_orig = urlparse(
            clean_url if "://" in clean_url else f"https://{clean_url}"
        )
        path = parsed_orig.path.strip("/")

        for ext in (".tar.gz", ".tar.bz2", ".tar.xz", ".tgz", ".zip"):
            if path.endswith(ext):
                path = path[: -len(ext)]
                break

        parts = [p for p in path.split("/") if p]
        raw_name = ""
        if "/dist/" in f"/{path}/":
            sub_parts = [p for p in f"/{path}/".split("/dist/")[-1].split("/") if p]
            raw_name = sub_parts[0] if sub_parts else ""
        elif "/pod/distribution/" in f"/{path}/":
            sub_parts = [
                p for p in f"/{path}/".split("/pod/distribution/")[-1].split("/") if p
            ]
            raw_name = sub_parts[0] if sub_parts else ""
        elif "/pod/" in f"/{path}/":
            sub_parts = [p for p in f"/{path}/".split("/pod/")[-1].split("/") if p]
            raw_name = sub_parts[0] if sub_parts else ""
        elif "/release/" in f"/{path}/":
            rel_parts = [p for p in f"/{path}/".split("/release/")[-1].split("/") if p]
            raw_name = rel_parts[-1] if rel_parts else ""
        elif parts:
            raw_name = parts[-1]

        raw_name = raw_name.replace("::", "-")
        match = re.match(r"^(.+)-(\d[\d._]*)$", raw_name)
        name = match.group(1) if match else raw_name

        if cls.is_url_valid(clean_url) and name:
            homepage = f"https://metacpan.org/dist/{name}/"
        else:
            homepage = parsed_orig.geturl()

        return {
            "name": name,
            "homepage": homepage,
            "backend": cls.name,
            "version_url": homepage,
            "version_scheme": cls.default_version_scheme,
        }

    @classmethod
    def check_feed(cls):
        """Return a generator over the latest uploads to CPAN

        by querying an RSS feed.
        """

        url = "https://metacpan.org/feed/recent"

        try:
            response = cls.call_url(url)
        except Exception as exc:  # pragma: no cover
            raise AnityaPluginException(f"Could not contact {url}") from exc

        try:
            root = ET.fromstring(response.text)
        except ET.ParseError as exc:
            raise AnityaPluginException(f"No XML returned by {url}") from exc

        for item in root.iter(tag="{http://purl.org/rss/1.0/}item"):
            title = item.find("{http://purl.org/rss/1.0/}title")
            if title is None or not title.text:
                continue
            try:
                name, version = title.text.rsplit("-", 1)
            except ValueError:
                _log.info(
                    "Unable to parse CPAN title %s into a package name and version",
                    title.text,
                )
                continue
            homepage = f"https://metacpan.org/dist/{name}/"  # noqa: E231
            yield name, homepage, cls.name, version

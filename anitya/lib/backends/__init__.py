# -*- coding: utf-8 -*-
# This file is a part of the Anitya project.
#
# Copyright © 2014-2020 Pierre-Yves Chibon <pingou@pingoured.fr>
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
# Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301  USA
"""The Anitya backends API."""

import fnmatch
import logging
import re
import socket

import urllib.request as urllib
from datetime import timedelta
from typing import List
from urllib.error import URLError

import arrow
from importlib import metadata
import requests
import six
from sqlalchemy import func, or_

from anitya.config import config as anitya_config
from anitya.lib.exceptions import AnityaPluginException
from anitya.lib.versions import GLOBAL_DEFAULT, RpmVersion

REGEX = anitya_config["DEFAULT_REGEX"]

# Default headers for requests
REQUEST_HEADERS = {
    "User-Agent": f"Anitya {metadata.version('anitya')} at release-monitoring.org",
    "From": anitya_config.get("ADMIN_EMAIL"),
    "If-modified-since": arrow.Arrow(1970, 1, 1).format("ddd, DD MMM YYYY HH:mm:ss")
    + " GMT",
}

_log = logging.getLogger(__name__)


# Use a common http session, so we don't have to go re-establishing https
# connections over and over and over again.
http_session = requests.session()


class BaseBackend(object):
    """
    The base class that all the different backends should extend.

    Attributes:
        name (str): The backend name. This is displayed to the user and used in
            URLs.
        examples (list): A list of strings that are displayed to the user to
            indicate example project URLs.
        default_regex (str): A regular expression to use by default with the
            backend.
        more_info (str): A string that provides more detailed information to
            the user about the backend.
        default_version_scheme (str): The default version scheme for this
            backend. This is only used if both the project and the ecosystem
            the project is a part of do not define a default version scheme.
            If this is not defined, :data:`anitya.lib.versions.GLOBAL_DEFAULT`
            is used.
        check_interval (`datetime.timedelta`): Interval which is used for periodic
            checking for new versions. This could be overriden by backend plugin.
        required_version_url (bool): This flag will let us know if the version URL
            is required field on project backend. Default is False as most of the
            backends don't require it.
    """

    name: str = "Base"
    examples: List[str]
    default_regex: str
    more_info: str
    default_version_scheme = GLOBAL_DEFAULT
    check_interval = timedelta(hours=1)
    required_version_url: bool = False
    is_repo: bool = False
    multi_host: bool = False
    check_name_or_url: bool = False

    @classmethod
    def expand_subdirs(cls, url, last_change=None, glob_char="*"):
        """Expand dirs containing ``glob_char`` in the given URL with the latest
        Example URL: ``https://www.example.com/foo/*/``

        The globbing char can be bundled with other characters enclosed within
        the same slashes in the URL like ``/rel*/``.

        Code originally from Till Maas as part of
        `cnucnu <https://fedorapeople.org/cgit/till/public_git/cnucnu.git/>`_

        """
        glob_pattern = f"/([^/]*{re.escape(glob_char)}[^/]*)/"
        glob_match = re.search(glob_pattern, url)
        if not glob_match:
            return url
        glob_str = glob_match.group(1)

        # url until first slash before glob_match
        url_prefix = url[0 : glob_match.start() + 1]

        # everything after the slash after glob_match
        url_suffix = url[glob_match.end() :]

        html_regex = re.compile(r'\bhref\s*=\s*["\']([^"\'/]+)/["\']', re.I)
        text_regex = re.compile(r"^d.+\s(\S+)\s*$", re.I | re.M)

        if url_prefix != "":
            resp = cls.call_url(url_prefix, last_change=last_change)
            # When FTP server is called, Response object is not created
            # and we get binary string instead
            try:
                dir_listing = resp.text
            except AttributeError:
                dir_listing = resp
            if not dir_listing:
                return url
            subdirs = []
            regex = url.startswith("ftp://") and text_regex or html_regex
            for match in regex.finditer(dir_listing):
                subdir = match.group(1)
                if subdir not in (".", "..") and fnmatch.fnmatch(subdir, glob_str):
                    subdirs.append(subdir)
            if not subdirs:
                return url
            sorted_subdirs = sorted([RpmVersion(s) for s in subdirs])
            latest = sorted_subdirs[-1].version

            url = f"{url_prefix}{latest}/{url_suffix}"
            return cls.expand_subdirs(url, last_change=last_change, glob_char=glob_char)
        return url

    @classmethod
    def get_version(cls, project):  # pragma: no cover
        """Method called to retrieve the latest version of the projects
        provided, project that relies on the backend of this plugin.

        Attributes:
            project (:obj:`anitya.db.models.Project`): Project object whose backend
                corresponds to the current plugin.

        Returns:
            str: Latest version found upstream

        Raises:
            AnityaPluginException: A
                :obj:`anitya.lib.exceptions.AnityaPluginException` exception
                when the versions cannot be retrieved correctly

        """
        ordered_versions = cls.get_ordered_versions(project)
        if not ordered_versions:
            raise AnityaPluginException(
                f"Could not retrieve latest version for {project.name}"
            )
        return ordered_versions[-1]

    @classmethod
    def get_version_url(cls, project):  # pragma: no cover
        """Method called to retrieve the url used to check for new version
        of the project provided, project that relies on the backend of this plugin.

        Attributes:
            project (:obj:`anitya.db.models.Project`): Project object whose backend
                corresponds to the current plugin.

        Returns:
            str: url used for version checking
        """
        pass

    @classmethod
    def get_versions(cls, project):  # pragma: no cover
        """Method called to retrieve all the versions (that can be found)
        of the projects provided, project that relies on the backend of
        this plugin.

        Attributes:
            project (:obj:`anitya.db.models.Project`): Project object whose backend
                corresponds to the current plugin.

        Returns:
            :obj:`list`: A list of all the possible releases found. The items
                in the list can either be strings of versions or dictionaries
                containing at minimum the version (in a `version` key).

        Raises:
            AnityaPluginException: A
                :obj:`anitya.lib.exceptions.AnityaPluginException` exception
                when the versions cannot be retrieved correctly

        """
        pass

    @classmethod
    def is_url_valid(cls, url: str) -> bool:
        """
        Used to recognize if the URL is valid for the backend.

        Attributes:
            url (str): URL to check

        Returns:
            True if the URL is valid or false.
        """
        return False

    @classmethod
    def parse_url(cls, url: str) -> dict:
        """
        Parse url to obtain project related data.

        Attributes:
            url (str): URL to check

        Returns:
            Dictionary containing project related data.

        Raises:
            NotImplementedError: If backend does not
                support batch updates.
        """
        homepage = url
        version_url = url
        name = url.rstrip("/").split("/")[-1]
        version_scheme = "RPM"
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

    @classmethod
    def get_ordered_versions(cls, project):
        """Method called to retrieve all the versions (that can be found)
        of the projects provided, ordered from the oldest to the newest.

        Attributes:
            project (:obj:`anitya.db.models.Project`): Project object whose backend
                corresponds to the current plugin.

        Returns:
            :obj:`list`: A sorted list of all the possible releases found

        Raises:
            AnityaPluginException: A
                :obj:`anitya.lib.exceptions.AnityaPluginException` exception
                when the versions cannot be retrieved correctly

        """
        vlist = cls.get_versions(project)
        sorted_versions = project.create_version_objects(vlist)
        return [v.version for v in sorted_versions]

    @classmethod
    def _filter_versions(cls, version, filter_list):
        """
        Method used to call as argument of Python filter function.

        Attributes:
            version (:obj:`list`): List of versions. For example ["1.0.0, 1.0.0-alpha"]
            filter_list (:obj:`list`): List of strings to use as filter.

        Returns:
            (bool): Result of the filter.
        """
        for filter_str in filter_list:
            if filter_str and filter_str in version:
                return True
        return False

    @classmethod
    def filter_versions(cls, versions, filter_string):
        """Method called to filter versions list by filter_string.
        Filter string is first parsed by delimiter and then applied on list of versions.
        For example: list of versions ["1.0.0", "1.0.0-alpha", "1.0.0-beta"]
        when filtered by "alpha;beta" will return ["1.0.0"].

        Attributes:
            versions (:obj:`list`): List of versions. For example ["1.0.0, 1.0.0-alpha"]
            filter_string (str): String to use for filtering.
                It contains list of strings delimited by ";".

        Returns:
            :obj:`list`: A list of filtered versions.
        """
        _log.debug("Filtering versions '%s' by filter '%s'", versions, filter_string)
        filtered_versions = versions
        if filter_string:
            filter_list = filter_string.split(";")
            filtered_versions = [
                version
                for version in versions
                if not cls._filter_versions(version, filter_list)
            ]

        _log.debug("Filtered versions '%s'", filtered_versions)
        return filtered_versions

    @classmethod
    def call_url(cls, url, last_change=None, insecure=False):
        """Dedicated method to query a URL.

        It is important to use this method as it allows to query them with
        a defined user-agent header thus informing the projects we are
        querying what our intentions are.

        To prevent downloading the whole content of the page each time the url is called.
        We are using If-modified-since header field.

        Attributes:
            url (str): The url to request (get).
            last_change (`arrow.Arrow`, optional): Time when the latest version was obtained.
                This value is used in If-modified-since header field. If there is no value
                provided we will use start of the epoch (1.1. 1970).
            insecure (bool, optional): Flag for secure/insecure connection.
                Defaults to False.

        Returns:
            In case of FTP url it returns binary encoded string
            otherwise :obj:`requests.Response` object.

        """
        headers = REQUEST_HEADERS.copy()
        if last_change:
            headers["If-modified-since"] = (
                last_change.format("ddd, DD MMM YYYY HH:mm:ss") + " GMT"
            )
        if "*" in url:
            url = cls.expand_subdirs(url, last_change)  # pragma: no cover

        if url.startswith("ftp://") or url.startswith("ftps://"):
            socket.setdefaulttimeout(30)

            req = urllib.Request(url)
            req.add_header("User-Agent", headers["User-Agent"])
            req.add_header("From", headers["From"])
            try:
                # Ignore this bandit issue, the url is checked above
                resp = urllib.urlopen(req)  # nosec # pylint: disable=R1732
                content = resp.read().decode()
            except URLError as e:
                raise AnityaPluginException(
                    f'Could not call "{url}" with error: {e.reason}'
                ) from e
            except UnicodeDecodeError as e:
                raise AnityaPluginException(
                    f"FTP response cannot be decoded with UTF-8: {url}"
                ) from e

            return content

        else:
            # Works around https://github.com/kennethreitz/requests/issues/2863
            # Currently, requests does not start new TCP connections based on
            # TLS settings. This means that if a connection is ever started to
            # a host with `verify=False`, further requests to that
            # (scheme, host, port) combination will also be insecure, even if
            # `verify=True` is passed to requests.
            #
            # This starts a new session which is immediately discarded when the
            # request is insecure. We don't get to pool connections for these
            # requests, but it stops us from making insecure requests by
            # accident. This can be removed in requests-3.0.
            if insecure:
                with requests.Session() as r_session:
                    resp = r_session.get(url, headers=headers, timeout=60, verify=False)
            else:
                resp = http_session.get(url, headers=headers, timeout=60, verify=True)

            return resp

    @classmethod
    def _base_query(cls, session, project):
        """Build base query filtered by backend and excluding the current project."""
        from anitya.db import models

        query = session.query(models.Project).filter(models.Project.backend == cls.name)
        if project.id:
            query = query.filter(models.Project.id != project.id)
        return query

    @classmethod
    def check_duplicate(cls, session, project):
        """
        Check if a project with the same backend and identifying fields
        already exists in the database.

        If `is_repo` is True, checks by normalized repository identifier.
        If `required_version_url` is True, checks by version_url.
        Otherwise matches by case-insensitive project name (default for package/ecosystem backends).

        Args:
            session (sqlalchemy.orm.Session): Database session.
            project (anitya.db.models.Project): Candidate project.

        Returns:
            anitya.db.models.Project or None: Existing duplicate project if found.
        """
        if cls.is_repo:
            return cls._check_repo_duplicate(
                session, project, multi_host=cls.multi_host
            )

        if cls.check_name_or_url:
            target = (project.version_url or project.name or "").strip().lower()
            if not target:
                return None
            from anitya.db import models

            return (
                cls._base_query(session, project)
                .filter(
                    or_(
                        func.lower(models.Project.name) == target,
                        func.lower(models.Project.version_url) == target,
                    )
                )
                .first()
            )

        if cls.required_version_url:
            if not project.version_url:
                return None
            from anitya.db import models

            clean_vurl = project.version_url.strip().rstrip("/")
            return (
                cls._base_query(session, project)
                .filter(func.rtrim(models.Project.version_url, "/") == clean_vurl)
                .first()
            )

        if not project.name:
            return None
        from anitya.db import models

        return (
            cls._base_query(session, project)
            .filter(func.lower(models.Project.name) == project.name.strip().lower())
            .first()
        )

    @classmethod
    def _extract_repo_identifier(cls, project, multi_host=False):
        """
        Extract the normalized repository identifier (e.g. owner/repo or host/owner/repo)
        from a project.
        """
        url = project.version_url or ""
        if not url and project.homepage:
            url = project.homepage

        url = url.strip()
        if not url:
            return None

        # Strip query parameters and anchors
        url = re.sub(r"[?#].*$", "", url)

        # If multi-host and url does not have scheme/host, try to extract host from homepage
        if multi_host and not re.match(r"^https?://", url) and project.homepage:
            host_match = re.match(r"^(https?://[^/]+)", project.homepage.strip())
            if host_match:
                stripped = url.lstrip("/")
                url = f"{host_match.group(1)}/{stripped}"

        if multi_host:
            url = re.sub(r"^https?://", "", url)
        else:
            url = re.sub(r"^https?://[^/]+(?:/|$)", "", url)

        url = url.strip("/")
        # Remove GitLab/GitHub subpaths like /-/tags, /-/releases
        url = re.sub(r"/-(?:/tags|/releases)?$", "", url)
        # Remove trailing /tags, /releases, /downloads only when preceded by owner/repo
        url = re.sub(r"^(.+/[^/]+)/(?:tags|releases|downloads)$", r"\1", url)
        # Remove .git suffix
        url = re.sub(r"\.git$", "", url)
        return url.strip("/") or None

    @classmethod
    def _check_repo_duplicate(cls, session, project, multi_host=False):
        """
        Check for duplicate repository projects by normalized repository identifier.
        """
        repo_id = cls._extract_repo_identifier(project, multi_host=multi_host)
        if not repo_id:
            return None
        from anitya.db import models

        query = cls._base_query(session, project)
        escaped_repo = repo_id.replace("%", r"\%")
        candidates = query.filter(
            or_(
                models.Project.version_url.ilike(f"%{escaped_repo}%", escape="\\"),
                models.Project.homepage.ilike(f"%{escaped_repo}%", escape="\\"),
            )
        ).all()
        for cand in candidates:
            cand_repo_id = cls._extract_repo_identifier(cand, multi_host=multi_host)
            if cand_repo_id and cand_repo_id.lower() == repo_id.lower():
                candidate_settings = (
                    project.version_prefix,
                    project.regex,
                    project.version_filter,
                    project.pre_release_filter,
                    project.releases_only,
                    project.version_pattern,
                )
                candidate_settings = tuple(
                    value.strip() if isinstance(value, str) else value
                    for value in candidate_settings
                )
                existing_settings = (
                    cand.version_prefix,
                    cand.regex,
                    cand.version_filter,
                    cand.pre_release_filter,
                    cand.releases_only,
                    cand.version_pattern,
                )
                existing_settings = tuple(
                    value.strip() if isinstance(value, str) else value
                    for value in existing_settings
                )
                if candidate_settings == existing_settings:
                    return cand
        return None


def get_versions_by_regex(url, regex, project, insecure=False):
    """For the provided url, return all the version retrieved via the
    specified regular expression.

    """
    if not (url and url.strip()):
        raise AnityaPluginException(
            f'{project.name}: missing version URL for "{project.backend}" backend'
        )

    last_change = project.get_time_last_created_version()
    try:
        req = BaseBackend.call_url(url, last_change=last_change, insecure=insecure)
    except Exception as err:
        _log.error("%s ERROR: %s", project.name, str(err))
        raise AnityaPluginException(
            f'Could not call : "{url}" of "{project.name}", with error: {str(err)}'
        ) from err

    if not isinstance(req, six.string_types):
        # Not modified
        if req.status_code == 304:
            return []

        try:
            req.raise_for_status()
        except requests.exceptions.HTTPError as err:
            _log.error("%s ERROR: %s", project.name, str(err))
            raise AnityaPluginException(
                f'Could not call : "{url}" of "{project.name}", with error: {str(err)}'
            ) from err

        req = req.text

    return get_versions_by_regex_for_text(req, url, regex, project)


def get_versions_by_regex_for_text(text, url, regex, project):
    """For the provided text, return all the version retrieved via the
    specified regular expression.

    """

    try:
        upstream_versions = list(set(re.findall(regex, text)))
    except re.error as err:
        raise AnityaPluginException(
            f"{project.name}: invalid regular expression"
        ) from err

    for index, version in enumerate(upstream_versions):
        # If the version retrieved is a tuple, re-constitute it
        if isinstance(version, tuple):
            version = ".".join([v for v in version if not v == ""])

        upstream_versions[index] = version

        if " " in version:
            raise AnityaPluginException(
                f"{project.name}: invalid upstream version: >{version}< - {url} "
                f"- {regex} "
            )
    if len(upstream_versions) == 0:
        raise AnityaPluginException(
            f"{project.name}: no upstream version found. - {url} - {regex}"
        )
    # Filter retrieved versions
    filtered_versions = BaseBackend.filter_versions(
        upstream_versions, project.version_filter
    )

    return filtered_versions

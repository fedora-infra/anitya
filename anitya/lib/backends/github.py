# -*- coding: utf-8 -*-

"""
(c) 2014-2025 - Copyright Red Hat Inc

Authors:
  Pierre-Yves Chibon <pingou@pingoured.fr>
  Michal Konecny <mkonecny@redhat.com>

"""

import logging
from urllib.parse import urlparse

import arrow

from anitya.config import config
from anitya.lib import utilities
from anitya.lib.backends import REQUEST_HEADERS, BaseBackend, http_session
from anitya.lib.exceptions import AnityaPluginException, RateLimitException

API_URL = "https://api.github.com/graphql"

_log = logging.getLogger(__name__)


class GithubBackend(BaseBackend):
    """The custom class for projects hosted on github.com.

    This backend is using GitHub API v4 to query releases
    for projects hosted on github.com
    See: https://developer.github.com/v4/
    """

    name = "GitHub"
    is_repo = True
    default_version_scheme = "RPM"
    examples = [
        "https://github.com/fedora-infra/fedocal",
        "https://github.com/fedora-infra/pkgdb2",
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
        url = ""
        if project.version_url:
            url = project.version_url
        elif project.homepage and project.homepage.startswith("https://github.com/"):
            url = project.homepage.replace("https://github.com/", "")

        if url:
            if url.startswith(("github.com/", "www.github.com/")):
                url = f"https://{url}"
            parsed = urlparse(url)
            path = parsed.path.strip("/")
            parts = [p for p in path.split("/") if p]
            if len(parts) >= 2:
                owner = parts[0]
                repo = utilities.remove_suffix(parts[1], ".git")
                url = f"{owner}/{repo}"
            elif len(parts) == 1:
                url = parts[0]
            else:
                url = ""

        if url:
            url_template = "https://github.com/%(repo)s/%(release_or_tag)s"
            release_or_tag = "releases" if project.releases_only else "tags"
            return url_template % {"repo": url, "release_or_tag": release_or_tag}

        return ""

    @classmethod
    def _retrieve_versions(cls, owner, repo, project):
        query = prepare_query(owner, repo, project.releases_only)

        try:
            headers = REQUEST_HEADERS.copy()
            token = config["GITHUB_ACCESS_TOKEN"]
            if not token:
                raise AnityaPluginException("github_access_token not configured")
            headers["Authorization"] = f"bearer {token}"
            resp = http_session.post(
                API_URL,
                json={"query": query},
                headers=headers,
                timeout=60,
                verify=True,
            )
        except Exception as err:
            _log.debug("%s ERROR: %s", project.name, str(err))
            raise AnityaPluginException(
                f'Could not call : "{API_URL}" of "{project.name}", '
                f"with error: {str(err)}"
            ) from err

        if resp.ok:
            remaining = resp.headers.get("X-RateLimit-Remaining")
            if remaining is not None and int(remaining) == 0:
                _log.info("Github API ratelimit reached.")
                reset_ts = resp.headers.get("X-RateLimit-Reset")
                reset_time = (
                    arrow.Arrow.utcfromtimestamp(reset_ts)
                    if reset_ts is not None
                    else arrow.now("UTC").shift(hours=1)
                )
                raise RateLimitException(reset_time.isoformat())
            json = resp.json()
        elif resp.status_code == 403:
            reset_ts = resp.headers.get("X-RateLimit-Reset")
            if reset_ts is not None:
                _log.info("Github API ratelimit reached.")
                reset_time = arrow.Arrow.utcfromtimestamp(reset_ts)
                raise RateLimitException(reset_time.isoformat())
            raise AnityaPluginException(
                f"{project.name}: Server responded with status "
                f'"{resp.status_code}": "{resp.reason}"'
            )
        else:
            raise AnityaPluginException(
                f"{project.name}: Server responded with status "
                f'"{resp.status_code}": "{resp.reason}"'
            )

        versions = parse_json(json, project)
        _log.debug("Retrieved versions: %s", versions)
        return versions

    @classmethod
    def get_versions(cls, project):
        """Method called to retrieve all the versions (that can be found)
        of the projects provided, project that relies on the backend of
        this plugin.

        Args:
            project (:obj:`anitya.db.models.Project`): Project object whose backend
                corresponds to the current plugin.

        Returns:
            :obj:`list`: A list of all the possible releases found

        Raises:
            AnityaPluginException: A
                :obj:`anitya.lib.exceptions.AnityaPluginException` exception
                when the versions cannot be retrieved correctly

        """
        owner = None
        repo = None
        url = cls.get_version_url(project)
        if url:
            url = url.replace("https://github.com/", "")
            url = utilities.remove_suffix(url, "/releases")
            url = utilities.remove_suffix(url, "/tags")
        else:
            raise AnityaPluginException(
                f"Project {project.name} was incorrectly set up."
            )

        try:
            owner, repo = url.split("/")
        except ValueError as err:
            raise AnityaPluginException(
                f"""Project {project.name} was incorrectly set up.
                Can't parse owner and repo."""
            ) from err

        versions = cls._retrieve_versions(owner, repo, project)

        if len(versions) == 0:
            raise AnityaPluginException(f"{project.name}: No upstream version found.")

        # Filter retrieved versions
        filtered_versions = cls.filter_versions(
            [version["version"] for version in versions], project.version_filter
        )
        return [
            version for version in versions if version["version"] in filtered_versions
        ]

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
        return parsed.hostname in ("github.com", "www.github.com")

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
        if len(parts) >= 2:
            owner = parts[0]
            repo = utilities.remove_suffix(parts[1], ".git")
            name = repo
            version_url = f"{owner}/{repo}"

            has_subpath = len(parts) > 2
            is_git = parts[1].endswith(".git")
            has_query_or_frag = bool(parsed.query or parsed.fragment)
            is_http = parsed.scheme == "http"
            is_schemeless = "://" not in url
            if has_subpath or is_git or has_query_or_frag or is_http or is_schemeless:
                homepage = f"https://github.com/{owner}/{repo}"
            else:
                homepage = url
        else:
            name = ""
            version_url = ""
            homepage = "https://github.com/"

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


def parse_json(json, project):
    """Function for parsing json response

    Args:
        json (dict): Json dictionary to parse.
        project (:obj:`anitya.db.models.Project`): Project object whose backend
            corresponds to the current plugin.

    Returns:
        :obj:`list`: A list of all the possible releases found.

    Raises:
        AnityaPluginException: A
            :obj:`anitya.lib.exceptions.AnityaPluginException` exception
            when the versions cannot be retrieved correctly.
        RateLimitException: A
            :obj:`anitya.lib.exceptions.RateLimitException` exception
            when rate limit threshold is reached.

    """
    if "errors" in json:
        error_str = ""
        for error in json["errors"]:
            error_str += f"\"{error['type']}\": \"{error['message']}\"\n"
        raise AnityaPluginException(
            f"{project.name}: Server responded with following errors\n{error_str}"
        )
    if project.releases_only:
        json_data = json["data"]["repository"]["releases"]
    else:
        json_data = json["data"]["repository"]["refs"]

    total_count = json_data["totalCount"]

    if project.releases_only:
        _log.debug("Received %s releases for %s", total_count, project.name)
    else:
        _log.debug("Received %s tags for %s", total_count, project.name)

    versions = []

    for edge in json_data["edges"]:
        version = {}
        if project.releases_only:
            hook = edge["node"]["tag"]
        else:
            hook = edge["node"]

        if hook:
            version["version"] = hook["name"]
            version["commit_url"] = hook["target"]["commitUrl"]
            versions.append(version)
        else:
            _log.info(
                "Skipping release %s on %s, because it doesn't have associated tag",
                edge["node"]["name"],
                project.name,
            )

    return versions


def prepare_query(owner, repo, releases_only):
    """Function for preparing GraphQL query for specified repository

    Args:
        owner (str): Owner of the repository.
        repo (str): Repository name.
        releases_only (bool): Fetch releases instead of tags.

    Returns:
        str: GraphQL query.

    """
    tag_fragment = "name target { commitUrl }"

    fetch_args = {}

    if releases_only:
        fetch_obj = "releases"
        # get release name and follow release -> tag
        rel_tag_fragment = f"name tag {{ {tag_fragment} }}"  # noqa: E202,E201
        order_by_field = "CREATED_AT"
    else:
        fetch_obj = "refs"
        rel_tag_fragment = tag_fragment
        fetch_args["refPrefix"] = '"refs/tags/"'
        order_by_field = "TAG_COMMIT_DATE"

    fetch_args["orderBy"] = f"{{field: {order_by_field}, direction: ASC}}"
    fetch_args["last"] = "50"

    fetch_fragment = (
        f"{fetch_obj} ({', '.join(f'{k}: {v}' for k, v in fetch_args.items())})"
    )

    query = f"""
{{
    repository(owner: "{owner}", name: "{repo}") {{
        {fetch_fragment} {{
            totalCount
            edges {{
                node {{
                    {rel_tag_fragment}
                }}
            }}
        }}
    }}
    rateLimit {{
        limit
        remaining
        resetAt
    }}
}}"""  # noqa: E202

    return query

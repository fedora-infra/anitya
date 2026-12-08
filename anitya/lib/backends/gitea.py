# -*- coding: utf-8 -*-
#
# Copyright © 2023 Erol Keskin <erolkeskin.dev@gmail.com>
#
# This copyrighted material is made available to anyone wishing to use,
# modify, copy, or redistribute it subject to the terms and conditions
# of the GNU General Public License v.2, or (at your option) any later
# version.  This program is distributed in the hope that it will be
# useful, but WITHOUT ANY WARRANTY expressed or implied, including the
# implied warranties of MERCHANTABILITY or FITNESS FOR A PARTICULAR
# PURPOSE.  See the GNU General Public License for more details.  You
# should have received a copy of the GNU General Public License along
# with this program; if not, write to the Free Software Foundation,
# Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301, USA.
#
"""gitea"""

from urllib.parse import urlparse

from anitya.lib import utilities
from anitya.lib.backends import BaseBackend
from anitya.lib.exceptions import AnityaPluginException


class GiteaBackend(BaseBackend):
    """The custom class for projects hosted on gitea

    This backend can also be used for projects that are
    hosted on forgejo since forgejo is one-to-one compatible
    with gitea api.
    """

    name = "Gitea"
    default_version_scheme = "RPM"
    is_repo = True
    multi_host = True
    examples = [
        "https://codeberg.org/freedroid/freedroid-src.git",
        "https://codeberg.org/forgejo/forgejo",
    ]

    @staticmethod
    def _extract_repo_parts(path: str):
        """
        Extract repository path segments after stripping known Gitea subpaths and ``.git``.

        Args:
            path (str): URL path component to inspect.

        Returns:
            tuple: ``(parts, has_subpath)`` where ``parts`` is the list of non-empty
            path segments and ``has_subpath`` indicates whether a subpath was stripped.
        """
        clean_path = path.strip("/")
        has_subpath = False
        for subpath in (
            "/releases",
            "/tags",
            "/src",
            "/commits",
            "/branches",
            "/issues",
            "/pulls",
            "/archive",
            "/raw",
            "/wiki",
            "/activity",
            "/forks",
            "/stars",
            "/watchers",
        ):
            if subpath in f"/{clean_path}":
                clean_path = f"/{clean_path}".split(subpath)[0].strip("/")
                has_subpath = True

        path_no_git = utilities.remove_suffix(clean_path.rstrip("/"), ".git").strip("/")
        parts = [p for p in path_no_git.split("/") if p]
        return parts, has_subpath

    @classmethod
    def get_version_url(cls, project):
        """Method called to retrieve the url used to check for new version
        of the project provided, project that relies on the backend of this plugin.

        Args:
            project (:obj:`anitya.db.models.Project`): Project object whose backend
                corresponds to the current plugin.

        Returns:
            str: url used for version checking
        """
        url_template = "%(host)s/api/v1/repos/%(owner)s/%(repo)s/%(releases_or_tags)s"
        repo_url = ""

        if project.version_url:
            repo_url = project.version_url
        elif project.homepage:
            repo_url = project.homepage

        if not repo_url:
            return ""

        clean = repo_url.split("?")[0].split("#")[0].rstrip("/")
        if not clean.startswith(("http://", "https://")):
            clean = f"https://{clean}"
        parsed = urlparse(clean)
        host = f"{parsed.scheme}://{parsed.netloc}"
        parts, _ = cls._extract_repo_parts(parsed.path)
        if len(parts) < 2:
            return ""

        owner = parts[0]
        repo = parts[1]

        return url_template % {
            "host": host,
            "owner": owner,
            "repo": repo,
            "releases_or_tags": "releases" if project.releases_only else "tags",
        }

    @classmethod
    def get_versions(cls, project):
        """Method called to retrieve all the versions (that can be found)
        of the projects provided, project that relies on the backend of
        this plugin.

        Args:
            project (:obj:`anitya.db.models.Project`): Project object whose backend
                    corresponds to the current plugin.

        Returns:
            str: a list of all the possible releases found
        """
        url = cls.get_version_url(project)
        if not url:
            raise AnityaPluginException(
                f"Project {project.name} was incorrectly set up"
            )

        limit = 50
        page = 1
        versions = []
        while True:
            resp = cls.call_url(f"{url}?limit={limit}&page={page}")

            if resp.status_code != 200:
                raise AnityaPluginException(
                    f"{project.name}: Server responded with status "
                    f'"{resp.status_code}": "{resp.reason}"'
                )

            page_versions = [version["name"] for version in resp.json()]
            versions.extend(page_versions)
            if len(page_versions) < limit:
                break
            page += 1

        return cls.filter_versions(versions, project.version_filter)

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
            "codeberg.org",
            "www.codeberg.org",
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
        orig_url = url
        parsed_orig = urlparse(orig_url if "://" in orig_url else f"https://{orig_url}")
        host = parsed_orig.netloc or "codeberg.org"

        parts, has_subpath = cls._extract_repo_parts(parsed_orig.path)
        if len(parts) < 2:
            return {
                "name": "",
                "homepage": f"https://{host}/",
                "backend": cls.name,
                "version_url": "",
                "version_scheme": cls.default_version_scheme,
            }

        owner = parts[0]
        repo = parts[1]
        name = repo

        if has_subpath or parsed_orig.query or parsed_orig.fragment:
            clean_url = f"https://{host}/{owner}/{repo}"
            homepage = clean_url
            version_url = clean_url
        else:
            homepage = orig_url
            version_url = orig_url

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

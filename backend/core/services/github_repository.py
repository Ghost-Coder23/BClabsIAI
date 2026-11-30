"""Read-only GitHub repository inspection for the Development Agent.

Only canonical HTTPS GitHub.com repository URLs are accepted. API requests are
constructed against api.github.com; callers cannot provide an arbitrary host.
"""
import base64
import binascii
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen


class GitHubRepositoryError(Exception):
    """A safe, user-facing repository inspection error."""


_REPOSITORY_PART = re.compile(r"^[A-Za-z0-9_.-]+$")


def parse_repository_url(repository_url):
    parsed = urlparse((repository_url or "").strip())
    if (
        parsed.scheme != "https"
        or parsed.netloc.lower() != "github.com"
        or parsed.query
        or parsed.fragment
    ):
        raise GitHubRepositoryError("Only canonical HTTPS GitHub.com repository URLs are supported.")
    parts = [part for part in parsed.path.strip("/").split("/") if part]
    if len(parts) != 2:
        raise GitHubRepositoryError("Enter a repository URL in the form https://github.com/owner/repository.")
    owner, repository = parts
    if repository.endswith(".git"):
        repository = repository[:-4]
    if not _REPOSITORY_PART.fullmatch(owner) or not _REPOSITORY_PART.fullmatch(repository):
        raise GitHubRepositoryError("The GitHub repository URL contains an invalid owner or repository name.")
    return owner, repository


def _normalize_repository_path(path):
    raw_path = (path or "").strip()
    if "\\" in raw_path:
        raise GitHubRepositoryError("The requested repository path is invalid.")
    normalized = raw_path.strip("/")
    if normalized and any(part in ("", ".", "..") for part in normalized.split("/")):
        raise GitHubRepositoryError("The requested repository path is invalid.")
    return normalized


def _is_sensitive_repository_path(path):
    sensitive_names = {
        ".env",
        ".env.local",
        ".env.production",
        ".env.development",
        "id_rsa",
        "id_ed25519",
        "secrets.json",
        "credentials.json",
    }
    parts = [part.lower() for part in path.split("/") if part]
    if any(part in sensitive_names for part in parts):
        return True
    filename = parts[-1] if parts else ""
    return filename.endswith((".pem", ".key", ".p12", ".pfx", ".keystore"))


def _request_github(path, token=None):
    url = "https://api.github.com" + path
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "BC-Labs-AI-Development-Agent",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    credential = token if token is not None else os.environ.get("GITHUB_TOKEN", "")
    if credential:
        headers["Authorization"] = f"Bearer {credential}"
    request = Request(url, headers=headers, method="GET")
    try:
        with urlopen(request, timeout=12) as response:
            raw = response.read(1_000_001)
            if len(raw) > 1_000_000:
                raise GitHubRepositoryError("GitHub returned a response that is too large to inspect safely.")
            return json.loads(raw.decode("utf-8"))
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise GitHubRepositoryError(
                "GitHub denied repository access. For a private repository, configure a read-only GITHUB_TOKEN with access to that repository."
            ) from exc
        if exc.code == 404:
            raise GitHubRepositoryError(
                "Repository or file not found, or the configured GitHub token cannot access it."
            ) from exc
        if exc.code == 429:
            raise GitHubRepositoryError("GitHub rate limit reached. Try again later.") from exc
        raise GitHubRepositoryError(f"GitHub API request failed (HTTP {exc.code}).") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise GitHubRepositoryError("Could not reach GitHub. Check the server's network connection and try again.") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GitHubRepositoryError("GitHub returned an unreadable response.") from exc


def inspect_repository(repository_url, path="", token=None):
    owner, repository = parse_repository_url(repository_url)
    normalized_path = _normalize_repository_path(path)
    if normalized_path and _is_sensitive_repository_path(normalized_path):
        raise GitHubRepositoryError("Potential secret or credential files are blocked from repository inspection.")
    encoded_owner = quote(owner, safe="")
    encoded_repository = quote(repository, safe="")
    base = f"/repos/{encoded_owner}/{encoded_repository}"
    metadata = _request_github(base, token=token)

    content_path = base + "/contents"
    if normalized_path:
        content_path += "/" + "/".join(quote(part, safe="") for part in normalized_path.split("/"))
    contents = _request_github(content_path, token=token)

    result = {
        "repository": metadata.get("full_name", f"{owner}/{repository}"),
        "private": bool(metadata.get("private", False)),
        "default_branch": metadata.get("default_branch", ""),
        "html_url": metadata.get("html_url", f"https://github.com/{owner}/{repository}"),
        "description": metadata.get("description") or "",
        "path": normalized_path,
    }
    if isinstance(contents, list):
        result["kind"] = "directory"
        result["entries"] = [
            {
                "name": item.get("name", ""),
                "path": item.get("path", ""),
                "type": item.get("type", ""),
                "size": item.get("size", 0),
            }
            for item in contents[:300]
            if isinstance(item, dict)
        ]
        result["truncated"] = len(contents) > 300
        return result

    if not isinstance(contents, dict) or contents.get("type") != "file":
        raise GitHubRepositoryError("The requested path is not a file or directory.")
    if int(contents.get("size") or 0) > 512_000:
        raise GitHubRepositoryError("Files larger than 500 KB are not available to the first inspection release.")
    encoded = contents.get("content", "")
    try:
        decoded = base64.b64decode(encoded).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError, ValueError) as exc:
        raise GitHubRepositoryError("The requested file is not a supported UTF-8 text file.") from exc
    result.update({
        "kind": "file",
        "name": contents.get("name", ""),
        "sha": contents.get("sha", ""),
        "size": contents.get("size", 0),
        "content": decoded,
    })
    return result

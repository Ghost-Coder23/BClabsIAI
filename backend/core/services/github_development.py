from .github_repository import parse_repository_url

class DevelopmentAgentError(Exception):
    pass


import base64
import difflib
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from .github_repository import _is_sensitive_repository_path, _normalize_repository_path, parse_repository_url

MAX_FILES = 6
MAX_FILE_BYTES = 40000
MAX_TOTAL_BYTES = 150000
ALLOWED_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx", ".css", ".scss", ".html", ".json", ".yml", ".yaml", ".md", ".toml", ".ini", ".cfg", ".sql", ".xml"}
BLOCKED_PARTS = {"node_modules", "vendor", "dist", "build", ".next", "__pycache__", ".git", ".venv", "venv", "coverage", "staticfiles"}
BLOCKED_PREFIXES = (".github/workflows/", "deploy/", "infra/", "terraform/")


def _github(owner, repository, path, method="GET", payload=None):
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    url = "https://api.github.com" + path
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "BC-Labs-AI-Development-Agent", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    if data is not None:
        headers["Content-Type"] = "application/json"
    try:
        with urlopen(Request(url, data=data, headers=headers, method=method), timeout=25) as response:
            raw = response.read(2000001)
            if len(raw) > 2000000:
                raise DevelopmentAgentError("GitHub response exceeded the safe size limit.")
            return json.loads(raw.decode("utf-8")) if raw else {}
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise DevelopmentAgentError("GitHub denied access. Configure a repository-scoped token with Contents read/write permission.") from exc
        if exc.code == 404:
            raise DevelopmentAgentError("GitHub repository, branch, commit, or file was not found.") from exc
        if exc.code in (409, 422):
            raise DevelopmentAgentError("GitHub rejected the operation because the repository may have changed. Generate a fresh proposal.") from exc
        if exc.code == 429:
            raise DevelopmentAgentError("GitHub rate limit reached. Try again later.") from exc
        raise DevelopmentAgentError("GitHub API request failed (HTTP %s)." % exc.code) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise DevelopmentAgentError("Could not reach GitHub. Check the backend network connection.") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DevelopmentAgentError("GitHub returned an unreadable response.") from exc


def _base(repository_url):
    owner, repository = parse_repository_url(repository_url)
    return owner, repository, "/repos/%s/%s" % (quote(owner, safe=""), quote(repository, safe=""))


def _blocked(path):
    normalized = _normalize_repository_path(path)
    lowered = normalized.lower()
    parts = set(lowered.split("/"))
    suffix = os.path.splitext(lowered)[1]
    return (
        not normalized
        or _is_sensitive_repository_path(normalized)
        or any(part in BLOCKED_PARTS for part in parts)
        or any(lowered.startswith(prefix) for prefix in BLOCKED_PREFIXES)
        or suffix not in ALLOWED_SUFFIXES
        or lowered.endswith((".lock", ".min.js", ".min.css"))
    )


def _snapshot(repository_url, requested_paths, task):
    owner, repository, api = _base(repository_url)
    metadata = _github(owner, repository, api)
    branch = metadata.get("default_branch") or "main"
    if branch != "main":
        raise DevelopmentAgentError("The repository default branch is '%s'; this release only writes to main." % branch)
    ref = _github(owner, repository, api + "/git/ref/heads/main")
    base_sha = ref.get("object", {}).get("sha", "")
    if not base_sha:
        raise DevelopmentAgentError("Could not determine the current main commit.")
    commit = _github(owner, repository, api + "/git/commits/" + base_sha)
    tree_sha = commit.get("tree", {}).get("sha", "")
    if not tree_sha:
        raise DevelopmentAgentError("Could not inspect the main branch tree.")
    tree = _github(owner, repository, api + "/git/trees/" + tree_sha + "?recursive=1")
    if tree.get("truncated"):
        raise DevelopmentAgentError("Repository tree is too large. Specify exact file paths.")
    entries = {item.get("path"): item for item in tree.get("tree", []) if item.get("type") == "blob" and isinstance(item.get("path"), str)}
    if requested_paths:
        paths = [_normalize_repository_path(path) for path in requested_paths]
        if len(paths) > MAX_FILES or len(set(paths)) != len(paths):
            raise DevelopmentAgentError("Select up to six unique file paths.")
        for path in paths:
            if _blocked(path):
                raise DevelopmentAgentError("File path is blocked from automated editing: " + path)
            if path not in entries:
                raise DevelopmentAgentError("Requested file does not exist on main: " + path)
    else:
        words = set(task.lower().replace("/", " ").replace(".", " ").replace("_", " ").split())
        candidates = []
        for path, item in entries.items():
            if _blocked(path) or int(item.get("size") or 0) > MAX_FILE_BYTES:
                continue
            path_words = set(path.lower().replace("/", " ").replace(".", " ").replace("_", " ").split())
            score = len(words.intersection(path_words))
            if path.endswith(("models.py", "views.py", "serializers.py", "urls.py", "page.tsx", "page.ts", "api.ts")):
                score += 1
            candidates.append((score, path))
        candidates.sort(key=lambda row: (-row[0], len(row[1]), row[1]))
        paths = [path for score, path in candidates[:MAX_FILES] if score > 0]
        if not paths:
            paths = [path for score, path in candidates[:3]]
        if not paths:
            raise DevelopmentAgentError("No safe source files were found. Specify file paths.")
    files = []
    total = 0
    for path in paths:
        size = int(entries[path].get("size") or 0)
        if size > MAX_FILE_BYTES:
            raise DevelopmentAgentError("%s exceeds the 40 KB source limit." % path)
        blob = _github(owner, repository, api + "/git/blobs/" + entries[path]["sha"])
        try:
            import base64
            original = base64.b64decode(blob.get("content", "")).decode("utf-8")
        except (ValueError, UnicodeDecodeError) as exc:
            raise DevelopmentAgentError("%s is not a UTF-8 text file." % path) from exc
        if any(marker in original for marker in ("-----BEGIN PRIVATE KEY-----", "ghp_", "github_pat_", "sk-or-v1-")):
            raise DevelopmentAgentError("%s appears to contain a credential and was blocked." % path)
        total += len(original.encode("utf-8"))
        if total > MAX_TOTAL_BYTES:
            raise DevelopmentAgentError("Selected files exceed the total context size limit.")
        files.append({"path": path, "sha": entries[path]["sha"], "content": original})
    return owner, repository, api, base_sha, tree_sha, files

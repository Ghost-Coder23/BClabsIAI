# GitHub Development Agent — Repository Inspection

## First delivery: read-only repository access

The first GitHub integration is intentionally read-only. It allows an authenticated
staff user to inspect a project's configured GitHub repository without giving the
agent permission to change code.

### Configuration

Set `GITHUB_TOKEN` in the backend and Celery worker environment. Use a fine-grained
GitHub personal access token restricted to only the repositories BC Labs AI needs,
with **Contents: Read-only** and **Metadata: Read-only** permissions. Public
repositories can be inspected without a token, subject to GitHub's lower anonymous
rate limit.

Do not paste tokens into prompts, task descriptions, source files, GitHub issues,
or this documentation. Do not commit the token. Keep the backend and worker
environment values consistent. Rotate the token if it is exposed.

The current release reads `GITHUB_TOKEN` from the process environment. It does
not yet provide a UI for managing per-project GitHub credentials.

### Project workspace UI

Projects with a configured repository URL show a **Repository explorer** panel on
the project detail page. Staff can inspect the root, open folders, and preview
UTF-8 source files. The explorer is read-only; it does not expose edit, commit,
merge, or deployment controls.

### API

Staff-only endpoint:

```http
GET /api/github/repository/?project=<project_id>
GET /api/github/repository/?project=<project_id>&path=backend/core/models.py
```

The project must have a repository URL configured in its project record. Only
canonical HTTPS URLs of the form `https://github.com/owner/repository` are
accepted. GitHub Enterprise and arbitrary Git URLs are not supported in this
first delivery.

Directory responses include repository metadata and up to 300 immediate entries.
File responses include UTF-8 text files up to 500 KB. The API does not return
credentials or GitHub response headers. It rejects traversal paths, limits
response sizes, uses a fixed GitHub API host, and applies a network timeout.

### Current limitations

- No file writes, commits, branch creation, pull requests, merges, or deployments.
- No automated code generation or patch application yet.
- No GitHub webhook or CI status integration yet.
- No repository-level credential UI; the environment token is shared by the
  backend/worker deployment.
- The endpoint is staff-only and is not a client portal API.

## Next delivery

1. Add a Development Work Item with a repository, task, status, and audit events.
2. Let the AI inspect relevant files and return a proposed patch with rationale.
3. Show a human-readable diff and affected-file list for Chairman review.
4. Require explicit approval before any write to the repository.
5. Apply approved changes with optimistic SHA checks, record the commit, and
   trigger/inspect GitHub Actions.
6. Never allow an agent to merge or deploy to production without a separate
   Chairman approval.

The first implementation should continue using the repository's existing
`main` workflow. Do not silently create branches or pull requests.

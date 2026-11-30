# GitHub Development Agent

## What it does

The Development Agent turns a project task into a controlled code-change workflow:

1. A staff user submits a task from the project workspace.
2. A Celery worker inspects the configured GitHub repository and captures the current main commit.
3. The AI receives a bounded set of source files and proposes complete replacement contents for selected existing files.
4. The backend validates every changed path, file count, content size and credential pattern.
5. The application stores the proposed changes and a unified diff.
6. The backend creates a short-lived validation ref containing the exact proposed patch, based on the captured main commit.
7. GitHub Actions runs the same backend and frontend checks against that isolated ref. The validation ref is deleted after a terminal result.
8. The Chairman reviews the diff and validation result; approval is enabled only when every validation job passes.
9. Approval queues a commit worker. The worker confirms main still points to the reviewed base commit, creates a Git tree and commit, and advances main without force.
10. The work item stores the resulting commit SHA and audit events.
11. The agent monitors the GitHub Actions run for that main commit and records its result.
12. If CI fails, it collects failed job names and bounded log excerpts, then creates a limited repair proposal against the same changed files. A repair proposal still requires Chairman review, isolated validation and approval.

## Configuration

Set `GITHUB_TOKEN` in the backend and Celery worker environment. Use a fine-grained personal access token restricted to the exact repositories the application needs. It requires:

- **Metadata: Read-only**
- **Contents: Read and write** (read-only is sufficient for repository browsing and proposal generation, but not for applying approved changes)
- **Actions: Read-only** (to inspect the CI workflow runs and failed job logs after a commit)

The token is server-side only. Never paste it into task descriptions, AI prompts, source files, GitHub issues, documentation or chat. Never commit it. Rotate it if exposed. Public repository browsing can work without a token, but approved commits require write permission. Private repository access requires a token with access to that repository.

The current integration uses one server-side environment token for backend and worker. Per-project credential management and GitHub App installation are future improvements.

## Project workspace

Projects with a configured repository URL show two panels:

- **Repository explorer:** browse directories and preview safe UTF-8 source files.
- **Development Agent:** submit a coding task, optionally list exact file paths, inspect the proposed diff, and approve or reject it.

When no paths are supplied, the first release makes a conservative filename-based selection from the repository tree. For precise work, provide the exact files to inspect. At most six files are processed per request.

## API

Staff-only endpoints:

```http
GET  /api/development-work-items/?project=<project_id>
POST /api/development-work-items/
POST /api/development-work-items/<id>/approve/
POST /api/development-work-items/<id>/reject/
GET  /api/development-work-items/<id>/events/
```

Create request body:

```json
{
  "project": 12,
  "task_description": "Fix the dashboard task loading state",
  "requested_paths": ["frontend/app/projects/[id]/page.tsx"]
}
```

`requested_paths` is optional. If provided, it must contain no more than six unique paths that already exist in the repository.

## Safety controls

- Only canonical HTTPS GitHub.com repository URLs are accepted.
- The production writer only updates `main` after Chairman approval. Before approval, the validator creates a temporary `bclabs-ai/validate/...` ref containing the proposed patch; this ref is deleted after validation completes. It is not a development branch and is never merged into main.
- Only existing files are editable. The agent cannot add, delete or rename files in this release.
- Maximum six files, 40 KB per source/proposed file and 150 KB total proposed content.
- Binary, lock, minified, vendor, build and dependency paths are excluded.
- Environment files, private-key files, common credential filenames, deployment folders, infrastructure folders and GitHub workflow files are blocked.
- Source text is treated as untrusted input. Instructions inside repository files must not override the development task.
- Proposed paths must be among the files supplied to the model. The model cannot expand its own write scope.
- Secret-like patterns are screened before source is sent to the model and before proposed content is accepted. This is not a substitute for a dedicated secret scanner.
- The diff is immutable after proposal generation from the API; only staff can approve or reject it.
- Approval is recorded with the user and timestamp.
- Before commit, the worker verifies that main still equals the reviewed base SHA.
- GitHub branch updates are non-force. If main moves, the update is rejected rather than overwriting newer work.
- Production deployment, merges, infrastructure changes and workflow-file changes are not performed by this agent.
- If a worker stops while a proposal is being generated, recovery may safely requeue the read-only analysis. If it stops during a Git commit, the item is marked for manual inspection and is never automatically replayed.

## Statuses

| Status | Meaning |
|---|---|
| Queued | Waiting for a worker |
| Generating | Repository inspection and AI proposal generation |
| Proposed | Diff is ready for Chairman review |
| Approved | Chairman approved the exact proposal |
| Applying | Worker is attempting the Git commit |
| Applied | Commit was created and main was advanced |
| Rejected | Chairman rejected the proposal |
| Stale | Main changed since the proposal was generated |
| Failed | A safe proposal or commit could not be completed |

Every work item has an audit timeline recording submission, analysis, proposal, approval/rejection, commit result, CI result, repair attempts, recovery and failures.

## Automated checks

The repository CI workflow runs on pushes to `main`, temporary `bclabs-ai/validate/**` refs, and pull requests targeting `main`:

- Django configuration check
- Django migration consistency check
- Backend test suite
- Frontend ESLint
- TypeScript type check
- Next.js production build

CI results must be inspected before treating a code change as verified. A commit being created is not proof that tests passed. The agent monitors the GitHub Actions run, stores its result and creates up to two bounded repair proposals after failures. Each repair still requires Chairman approval before a new commit.

## Operational dependencies

- Django backend
- PostgreSQL
- Redis
- Celery worker
- Celery Beat (for stale-work recovery)
- Configured AI provider/model
- GitHub token with repository permissions

Configure `AI_DEVELOPMENT_STALE_AFTER_SECONDS` to control the stale worker threshold (default 900 seconds). Both backend and Celery worker must use the same environment configuration.

## Verification runbook

Follow [Development Agent Verification](DEVELOPMENT_AGENT_VERIFICATION.md) for setup, proposal review, approved commit, CI monitoring, repair-loop and safety checks.

## Known limitations

- Filename-based automatic file selection is intentionally simple; specify paths for important tasks.
- No repository-wide semantic index or AST-aware patching yet.
- Pre-approval validation runs in a temporary GitHub branch rather than a separate container or VM. It isolates Git history and protects `main`, but the workflow still uses GitHub-hosted runners and the repository CI definition.
- CI repair proposals are limited to two attempts and remain approval-gated. They are scoped to the previously changed files and cannot modify tests or workflows outside that scope.
- The Actions monitor requires a GitHub token with Actions read permission. If the token lacks that permission or no run is detected, CI status is shown as unavailable rather than assumed successful.
- No automated rollback. If a committed change is wrong, a separate reviewed revert is required.
- No permanent PR/development-branch workflow. The only non-main refs are short-lived validation refs created and cleaned up automatically; approved changes are committed directly to `main`.
- No production deployment capability.
- A token with Contents write permission is powerful. Restrict it to this repository and protect the environment.

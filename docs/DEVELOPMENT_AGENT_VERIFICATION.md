# Development Agent Verification Runbook

## Before using the feature

1. Configure a GitHub fine-grained token in the private backend/worker environment as `GITHUB_TOKEN`. Restrict it to the target repository and grant Metadata read, Contents read/write and Actions read.
2. Configure an AI provider and at least one enabled model in BC Labs AI, or configure the supported environment-provider fallback.
3. Start PostgreSQL, Redis, Django, the Celery worker and Celery Beat.
4. Apply database migrations with the normal backend startup command.
5. Configure the target project with a canonical GitHub HTTPS repository URL whose default branch is `main`.

Do not put credentials in task descriptions, source files, screenshots or Git commits.

## Proposal test

1. Open the project workspace.
2. In Development Agent, describe a small harmless change.
3. Supply one existing source file path to avoid automatic file selection ambiguity.
4. Submit the request.
5. Refresh or wait for automatic status polling.
6. Confirm the work item reaches Proposed and validation changes from Pending to Success.
7. Open the validation run and confirm the backend and frontend jobs tested the proposed patch.
8. Expand Review proposal and inspect the full diff, rationale, changed paths and base commit SHA.
9. Confirm the temporary `bclabs-ai/validate/...` ref is removed after a terminal result and `main` did not move.
10. Reject the proposal and confirm its status and audit event.

## Approved commit and CI test

1. Create a new small proposal against a non-critical test project/repository.
2. Wait for isolated pre-approval validation to finish successfully.
3. Review the complete diff and validation run, then approve it.
4. Confirm the work item moves through Approved and Applying.
5. Confirm the commit appears on main and its SHA is stored.
6. Confirm the post-commit CI monitor finds the push-triggered workflow run.
7. Confirm CI status changes to Success or Failure and the Actions run link opens.
8. If post-commit CI fails, confirm the system creates a repair proposal limited to the previously changed paths.
9. Confirm the repair proposal must pass isolated validation and still requires Chairman approval before commit.
10. Verify the repair limit stops after two attempts.

## Safety tests

- Submit a path traversal such as `../.env`; it must be rejected before GitHub is queried.
- Submit a private-key or environment file path; it must be blocked.
- Request a file not present on main; it must be rejected.
- Ask the model to modify a path not supplied in the source scope; the proposal must fail validation.
- Try to approve a proposal while isolated validation is Pending, Failed or Unavailable; the API must reject approval.
- Move main after a proposal is generated but before validation/approval; validation or applying it must mark the proposal stale/blocked and must not overwrite main.
- Remove Contents write permission; the proposal may be generated, but commit must fail safely.
- Remove Actions read permission; the commit may exist, but CI status must be Unavailable rather than falsely successful.
- Simulate a worker crash during analysis; recovery may requeue analysis.
- Simulate a worker crash during commit; recovery must require manual inspection and must not replay the commit.

## Evidence to retain

For each successful verification, retain:

- Development work item ID
- Reviewer and approval timestamp
- Changed file paths and reviewed base SHA
- Commit SHA and GitHub commit URL
- GitHub Actions run URL and conclusion
- Any repair work item IDs and their approval/commit trail

A commit is not considered verified until its CI result is visible. A production deployment is a separate workflow and remains outside the Development Agent's permissions.

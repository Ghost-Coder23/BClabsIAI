import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from core.models import DevelopmentWorkItem, Project
from core.services.github_development import (
    DevelopmentAgentError,
    _blocked,
    _parse_model_json,
    apply_approved_proposal,
    generate_proposal,
    inspect_development_ci,
    start_isolated_validation,
    inspect_isolated_validation,
)


class DevelopmentPathSafetyTests(SimpleTestCase):
    def test_blocks_secret_and_infrastructure_paths(self):
        for path in (".env", "config/private.pem", ".github/workflows/release.yml", "deploy/prod.py", "node_modules/pkg/index.js", "frontend/package-lock.json", "backend/uv.lock", "docker-compose.yml", "backend/config/settings.py"):
            with self.subTest(path=path):
                self.assertTrue(_blocked(path))

    def test_allows_application_source_paths(self):
        self.assertFalse(_blocked("backend/core/views.py"))
        self.assertFalse(_blocked("frontend/app/page.tsx"))
        self.assertFalse(_blocked("backend/requirements.txt"))

    def test_rejects_invalid_model_json(self):
        with self.assertRaises(DevelopmentAgentError):
            _parse_model_json("not json")


class DevelopmentProposalTests(SimpleTestCase):
    def setUp(self):
        self.project = Project(
            id=5, name="Example", slug="example",
            repository_url="https://github.com/example/repo", created_by_id=1,
        )
        self.item = DevelopmentWorkItem(
            id=9, project=self.project,
            task_description="Fix the project dashboard loading state",
            requested_paths=["frontend/app/page.tsx"],
            status=DevelopmentWorkItem.Status.QUEUED,
        )

    @patch("core.services.github_development._snapshot")
    @patch("core.services.ai_provider.generate_agent_response")
    def test_generates_reviewable_diff_for_allowed_file(self, mocked_ai, mocked_snapshot):
        original = 'export default function Page() { return <div>Old</div>; }' + "\n"
        proposed = 'export default function Page() { return <div>New</div>; }' + "\n"
        mocked_snapshot.return_value = (
            "example", "repo", "/repos/example/repo", "base123", "tree123",
            [{"path": "frontend/app/page.tsx", "sha": "blob123", "content": original}],
        )
        mocked_ai.return_value = (
            json.dumps({
                "summary": "Improve dashboard loading state",
                "rationale": "Show updated content.",
                "changes": [{"path": "frontend/app/page.tsx", "content": proposed}],
            }),
            "test-model", "test-provider", {},
        )

        with patch.object(self.item, "save"):
            result = generate_proposal(self.item)

        self.assertEqual(result.status, DevelopmentWorkItem.Status.PROPOSED)
        self.assertEqual(result.base_commit_sha, "base123")
        self.assertEqual(result.patch_files[0]["original_sha"], "blob123")
        self.assertIn("-export default", result.diff_text)
        self.assertIn("+export default", result.diff_text)

    @patch("core.services.github_development._snapshot")
    @patch("core.services.ai_provider.generate_agent_response")
    def test_rejects_ai_change_outside_supplied_paths(self, mocked_ai, mocked_snapshot):
        mocked_snapshot.return_value = (
            "example", "repo", "/repos/example/repo", "base123", "tree123",
            [{"path": "frontend/app/page.tsx", "sha": "blob123", "content": "const x = 1;" + "\n"}],
        )
        mocked_ai.return_value = (
            json.dumps({
                "summary": "Unsafe",
                "rationale": "Test",
                "changes": [{"path": "backend/config/settings.py", "content": "SECRET = 'x'"}],
            }),
            "test-model", "test-provider", {},
        )

        with patch.object(self.item, "save"):
            with self.assertRaises(DevelopmentAgentError):
                generate_proposal(self.item)


class DevelopmentApplyTests(SimpleTestCase):
    @patch("core.services.github_development._github")
    def test_refuses_to_apply_when_main_has_moved(self, mocked_github):
        item = DevelopmentWorkItem(
            id=1,
            project=Project(
                id=5, name="Example", slug="example",
                repository_url="https://github.com/example/repo", created_by_id=1,
            ),
            task_description="Change the dashboard title",
            base_commit_sha="reviewed-sha",
            status=DevelopmentWorkItem.Status.APPROVED,
            validation_status="success",
            patch_files=[{"path": "frontend/app/page.tsx", "proposed_content": "new"}],
        )
        mocked_github.return_value = {"object": {"sha": "newer-sha"}}

        with patch.object(item, "save"):
            result = apply_approved_proposal(item)

        self.assertEqual(result.status, DevelopmentWorkItem.Status.STALE)
        self.assertIn("changed after review", result.error_message)
        self.assertEqual(mocked_github.call_count, 1)

    def test_refuses_unapproved_proposal(self):
        item = DevelopmentWorkItem(status=DevelopmentWorkItem.Status.PROPOSED)
        with self.assertRaises(DevelopmentAgentError):
            apply_approved_proposal(item)


class DevelopmentWorkItemAPITests(TestCase):
    def setUp(self):
        from rest_framework.test import APIClient
        self.client = APIClient()
        self.user = get_user_model().objects.create_superuser(
            username="chairman", email="chairman@example.test", password="not-used-here",
        )
        self.project = Project.objects.create(
            name="Development test project",
            slug="development-test-project",
            repository_url="https://github.com/example/repo",
            created_by=self.user,
        )
        self.client.force_authenticate(user=self.user)

    @patch("core.tasks.generate_development_proposal.delay")
    def test_staff_can_submit_a_development_request(self, mocked_delay):
        response = self.client.post("/api/development-work-items/", {
            "project": self.project.pk,
            "task_description": "Add a project workspace summary card",
            "requested_paths": ["frontend/app/page.tsx"],
        }, format="json")

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["status"], DevelopmentWorkItem.Status.QUEUED)
        mocked_delay.assert_called_once_with(response.data["id"])

    def test_non_staff_cannot_submit_development_requests(self):
        member = get_user_model().objects.create_user(username="member", password="not-used")
        self.client.force_authenticate(user=member)
        response = self.client.post("/api/development-work-items/", {
            "project": self.project.pk,
            "task_description": "Add a project workspace summary card",
        }, format="json")
        self.assertEqual(response.status_code, 403)

    @patch("core.tasks.apply_development_proposal.delay")
    def test_only_proposed_item_can_be_approved(self, mocked_delay):
        item = DevelopmentWorkItem.objects.create(
            project=self.project, requested_by=self.user,
            task_description="Add a project workspace summary card",
            status=DevelopmentWorkItem.Status.PROPOSED,
            validation_status="success",
            base_commit_sha="reviewed-sha",
            patch_files=[{"path": "frontend/app/page.tsx", "proposed_content": "updated"}],
        )
        response = self.client.post("/api/development-work-items/%s/approve/" % item.pk, {}, format="json")
        self.assertEqual(response.status_code, 202)
        item.refresh_from_db()
        self.assertEqual(item.status, DevelopmentWorkItem.Status.APPROVED)
        self.assertEqual(item.approved_by, self.user)
        mocked_delay.assert_called_once_with(item.pk)

    def test_cannot_approve_until_isolated_validation_passes(self):
        item = DevelopmentWorkItem.objects.create(
            project=self.project, requested_by=self.user,
            task_description="Add a project workspace summary card",
            status=DevelopmentWorkItem.Status.PROPOSED,
            validation_status="pending",
            base_commit_sha="reviewed-sha",
            patch_files=[{"path": "frontend/app/page.tsx", "proposed_content": "updated"}],
        )
        response = self.client.post("/api/development-work-items/%s/approve/" % item.pk, {}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(item.status, DevelopmentWorkItem.Status.PROPOSED)

    @patch("core.services.github_development.cleanup_isolated_validation_ref", return_value=True)
    def test_rejecting_proposal_deletes_temporary_validation_branch(self, mocked_cleanup):
        item = DevelopmentWorkItem.objects.create(
            project=self.project, requested_by=self.user,
            task_description="Add a project workspace summary card",
            status=DevelopmentWorkItem.Status.PROPOSED,
            validation_status="pending",
            validation_branch="bclabs-ai/validate/99-base1234",
            base_commit_sha="reviewed-sha",
            patch_files=[{"path": "frontend/app/page.tsx", "proposed_content": "updated"}],
        )
        response = self.client.post("/api/development-work-items/%s/reject/" % item.pk, {}, format="json")
        self.assertEqual(response.status_code, 200)
        item.refresh_from_db()
        self.assertEqual(item.status, DevelopmentWorkItem.Status.REJECTED)
        mocked_cleanup.assert_called_once_with(item)

    @patch("core.tasks.apply_development_proposal.delay")
    def test_approved_item_is_queued_only_once(self, mocked_delay):
        item = DevelopmentWorkItem.objects.create(
            project=self.project, requested_by=self.user,
            task_description="Add a project workspace summary card",
            status=DevelopmentWorkItem.Status.APPROVED,
            base_commit_sha="reviewed-sha",
            patch_files=[{"path": "frontend/app/page.tsx", "proposed_content": "updated"}],
        )
        response = self.client.post("/api/development-work-items/%s/approve/" % item.pk, {}, format="json")
        self.assertEqual(response.status_code, 400)
        mocked_delay.assert_not_called()


class DevelopmentCIMonitoringTests(SimpleTestCase):
    def setUp(self):
        self.item = DevelopmentWorkItem(
            id=41,
            project=Project(
                id=5, name="Example", slug="example",
                repository_url="https://github.com/example/repo", created_by_id=1,
            ),
            task_description="Update dashboard",
            commit_sha="commit123",
            status=DevelopmentWorkItem.Status.APPLIED,
        )

    @patch("core.services.github_development._github")
    def test_records_successful_main_branch_ci_run(self, mocked_github):
        mocked_github.return_value = {
            "workflow_runs": [{
                "id": 9001,
                "head_sha": "commit123",
                "head_branch": "main",
                "event": "push",
                "status": "completed",
                "conclusion": "success",
                "html_url": "https://github.com/example/repo/actions/runs/9001",
            }]
        }
        with patch.object(self.item, "save"):
            result = inspect_development_ci(self.item)

        self.assertEqual(result["state"], "success")
        self.assertEqual(self.item.ci_status, "success")
        self.assertEqual(self.item.ci_run_id, 9001)
        self.assertEqual(self.item.ci_run_url, "https://github.com/example/repo/actions/runs/9001")

    @patch("core.services.github_development._github")
    def test_waits_when_ci_run_has_not_started(self, mocked_github):
        mocked_github.return_value = {"workflow_runs": []}
        with patch.object(self.item, "save"):
            result = inspect_development_ci(self.item)
        self.assertEqual(result["state"], "pending")
        self.assertEqual(self.item.ci_status, "pending")

    @patch("core.services.github_development._download_job_logs", return_value="AssertionError: expected 2 got 3")
    @patch("core.services.github_development._github")
    def test_collects_failed_job_context_for_bounded_repair(self, mocked_github, mocked_logs):
        mocked_github.side_effect = [
            {"workflow_runs": [{
                "id": 9002,
                "head_sha": "commit123",
                "head_branch": "main",
                "event": "push",
                "status": "completed",
                "conclusion": "failure",
                "html_url": "https://github.com/example/repo/actions/runs/9002",
            }]},
            {"jobs": [{"id": 55, "name": "Backend tests", "conclusion": "failure"}]},
        ]
        with patch.object(self.item, "save"):
            result = inspect_development_ci(self.item)
        self.assertEqual(result["state"], "failure")
        self.assertEqual(self.item.ci_status, "failure")
        self.assertIn("Backend tests", result["summary"])
        self.assertIn("AssertionError", result["failure_context"])
        mocked_logs.assert_called_once_with("example", "repo", "/repos/example/repo", 55)


class DevelopmentCommitTests(SimpleTestCase):
    @patch("core.services.github_development._github")
    def test_creates_commit_and_updates_main_without_force(self, mocked_github):
        item = DevelopmentWorkItem(
            id=8,
            project=Project(
                id=5, name="Example", slug="example",
                repository_url="https://github.com/example/repo", created_by_id=1,
            ),
            task_description="Change dashboard heading",
            summary="Update heading",
            base_commit_sha="base123",
            status=DevelopmentWorkItem.Status.APPLYING,
            validation_status="success",
            patch_files=[{
                "path": "frontend/app/page.tsx",
                "proposed_content": "export default function Page() { return <h1>Updated</h1>; }",
            }],
        )
        mocked_github.side_effect = [
            {"object": {"sha": "base123"}},
            {"tree": {"sha": "tree123"}},
            {"sha": "newtree123"},
            {"sha": "newcommit123"},
            {},
        ]
        with patch.object(item, "save"):
            result = apply_approved_proposal(item)

        self.assertEqual(result.status, DevelopmentWorkItem.Status.APPLIED)
        self.assertEqual(result.commit_sha, "newcommit123")
        update_ref = mocked_github.call_args_list[-1]
        self.assertEqual(update_ref.args[2], "/repos/example/repo/git/refs/heads/main")
        self.assertFalse(update_ref.kwargs["payload"]["force"])


class DevelopmentCITaskTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="ci-chairman", password="test-only", is_staff=True,
        )
        self.project = Project.objects.create(
            name="CI repair project", slug="ci-repair-project",
            repository_url="https://github.com/example/repo", created_by=self.user,
        )
        self.item = DevelopmentWorkItem.objects.create(
            project=self.project,
            requested_by=self.user,
            task_description="Fix the dashboard heading",
            status=DevelopmentWorkItem.Status.APPLIED,
            commit_sha="failedcommit",
            patch_files=[{
                "path": "frontend/app/page.tsx",
                "original_sha": "oldsha",
                "original_content": "old",
                "proposed_content": "new",
            }],
        )

    @patch("core.tasks.generate_development_proposal.delay")
    @patch("core.services.github_development.inspect_development_ci")
    def test_failed_ci_creates_bounded_repair_proposal_not_a_commit(self, mocked_ci, mocked_generate):
        mocked_ci.return_value = {
            "state": "failure",
            "summary": "GitHub Actions failed.",
            "failed_jobs": ["Frontend lint"],
            "failure_context": "ESLint reported an unused variable.",
        }
        from .tasks import monitor_development_ci

        result = monitor_development_ci.run(self.item.pk)

        self.assertEqual(result, "not_started")
        repair = DevelopmentWorkItem.objects.get(parent_work_item=self.item)
        self.assertEqual(repair.repair_attempt, 1)
        self.assertEqual(repair.status, DevelopmentWorkItem.Status.QUEUED)
        self.assertEqual(repair.requested_paths, ["frontend/app/page.tsx"])
        self.assertIn("ESLint reported an unused variable", repair.task_description)
        mocked_generate.assert_called_once_with(repair.pk)

    @patch("core.tasks.generate_development_proposal.delay")
    @patch("core.services.github_development.inspect_development_ci")
    def test_ci_repair_stops_after_two_attempts(self, mocked_ci, mocked_generate):
        self.item.repair_attempt = 2
        self.item.save(update_fields=["repair_attempt"])
        mocked_ci.return_value = {
            "state": "failure",
            "summary": "GitHub Actions failed.",
            "failed_jobs": ["Backend tests"],
            "failure_context": "Test failure",
        }
        from .tasks import monitor_development_ci

        monitor_development_ci.run(self.item.pk)

        self.assertFalse(DevelopmentWorkItem.objects.filter(parent_work_item=self.item).exists())
        mocked_generate.assert_not_called()


class DevelopmentWorkerTaskTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="worker-chairman", password="test-only", is_staff=True,
        )
        self.project = Project.objects.create(
            name="Worker test project", slug="worker-test-project",
            repository_url="https://github.com/example/repo", created_by=self.user,
        )
        self.item = DevelopmentWorkItem.objects.create(
            project=self.project,
            requested_by=self.user,
            task_description="Improve the project workspace",
            requested_paths=["frontend/app/page.tsx"],
        )

    @patch("core.tasks.start_isolated_development_validation.delay")
    @patch("core.services.github_development.generate_proposal")
    def test_generation_worker_stores_proposal_and_audit_event(self, mocked_generate, mocked_validation):
        def finish_proposal(item):
            item.status = DevelopmentWorkItem.Status.PROPOSED
            item.summary = "Project workspace improved"
            item.save(update_fields=["status", "summary", "updated_at"])
            return item

        mocked_generate.side_effect = finish_proposal
        from .tasks import generate_development_proposal

        result = generate_development_proposal.run(self.item.pk)
        self.item.refresh_from_db()
        self.assertEqual(result, DevelopmentWorkItem.Status.PROPOSED)
        self.assertEqual(self.item.status, DevelopmentWorkItem.Status.PROPOSED)
        self.assertTrue(self.item.events.filter(event_type="proposed").exists())
        mocked_validation.assert_called_once_with(self.item.pk)

    @patch("core.services.github_development.generate_proposal", side_effect=Exception("AI provider unavailable"))
    def test_generation_worker_records_failure(self, mocked_generate):
        from .tasks import generate_development_proposal

        result = generate_development_proposal.run(self.item.pk)
        self.item.refresh_from_db()
        self.assertEqual(result, DevelopmentWorkItem.Status.FAILED)
        self.assertIn("AI provider unavailable", self.item.error_message)
        self.assertTrue(self.item.events.filter(event_type="failed").exists())

    @patch("core.tasks.monitor_development_ci.delay")
    @patch("core.services.github_development.apply_approved_proposal")
    def test_commit_worker_starts_ci_monitor_after_success(self, mocked_apply, mocked_monitor):
        self.item.status = DevelopmentWorkItem.Status.APPROVED
        self.item.validation_status = "success"
        self.item.base_commit_sha = "base123"
        self.item.patch_files = [{"path": "frontend/app/page.tsx", "proposed_content": "updated"}]
        self.item.save(update_fields=["status", "validation_status", "base_commit_sha", "patch_files"])

        def apply(item):
            item.status = DevelopmentWorkItem.Status.APPLIED
            item.commit_sha = "commit123"
            item.save(update_fields=["status", "commit_sha", "updated_at"])
            return item

        mocked_apply.side_effect = apply
        from .tasks import apply_development_proposal

        result = apply_development_proposal.run(self.item.pk)
        self.item.refresh_from_db()
        self.assertEqual(result, DevelopmentWorkItem.Status.APPLIED)
        mocked_monitor.assert_called_once_with(self.item.pk)
        self.assertTrue(self.item.events.filter(event_type="applied").exists())

    @patch("core.tasks.generate_development_proposal.delay")
    def test_recovery_requeues_analysis_but_never_replays_interrupted_commit(self, mocked_generate):
        from datetime import timedelta
        from django.utils import timezone
        from .tasks import recover_stale_development_work_items

        applying = DevelopmentWorkItem.objects.create(
            project=self.project, requested_by=self.user,
            task_description="Commit approved change",
            status=DevelopmentWorkItem.Status.APPLYING,
        )
        stale_time = timezone.now() - timedelta(hours=1)
        DevelopmentWorkItem.objects.filter(pk=self.item.pk).update(
            status=DevelopmentWorkItem.Status.GENERATING, updated_at=stale_time,
        )
        DevelopmentWorkItem.objects.filter(pk=applying.pk).update(updated_at=stale_time)

        with self.captureOnCommitCallbacks(execute=True):
            result = recover_stale_development_work_items.run()
        self.item.refresh_from_db()
        applying.refresh_from_db()

        self.assertEqual(self.item.status, DevelopmentWorkItem.Status.QUEUED)
        self.assertEqual(applying.status, DevelopmentWorkItem.Status.FAILED)
        self.assertIn("Do not retry automatically", applying.error_message)
        self.assertEqual(result["requeued_analysis"], 1)
        self.assertEqual(result["manual_apply_inspections"], 1)
        mocked_generate.assert_called_once_with(self.item.pk)


class DevelopmentIsolatedValidationTests(SimpleTestCase):
    def setUp(self):
        self.item = DevelopmentWorkItem(
            id=77,
            project=Project(
                id=5, name="Example", slug="example",
                repository_url="https://github.com/example/repo", created_by_id=1,
            ),
            task_description="Update dashboard",
            base_commit_sha="base123456789",
            status=DevelopmentWorkItem.Status.PROPOSED,
            patch_files=[{
                "path": "frontend/app/page.tsx",
                "mode": "100644",
                "proposed_content": "export default function Page() { return <h1>Validated</h1>; }",
            }],
        )

    @patch("core.services.github_development._github")
    def test_creates_validation_commit_on_temporary_ref_not_main(self, mocked_github):
        mocked_github.side_effect = [
            {"object": {"sha": "base123456789"}},
            {"tree": {"sha": "base-tree"}},
            {"sha": "validation-tree"},
            {"sha": "validation-commit"},
            DevelopmentAgentError("GitHub repository, branch, commit, or file was not found."),
            {},
        ]
        with patch.object(self.item, "save"):
            result = start_isolated_validation(self.item)
        self.assertEqual(result.validation_status, "pending")
        self.assertTrue(result.validation_branch.startswith("bclabs-ai/validate/77-"))
        self.assertEqual(result.validation_commit_sha, "validation-commit")
        self.assertEqual(mocked_github.call_args_list[-1].args[2], "/repos/example/repo/git/refs")
        self.assertEqual(mocked_github.call_args_list[-1].kwargs["payload"]["ref"], "refs/heads/" + result.validation_branch)

    def test_commit_service_rejects_unvalidated_proposal(self):
        self.item.status = DevelopmentWorkItem.Status.APPROVED
        self.item.validation_status = "pending"
        with self.assertRaises(DevelopmentAgentError):
            apply_approved_proposal(self.item)

    @patch("core.services.github_development._github")
    def test_waits_for_matching_validation_workflow(self, mocked_github):
        self.item.validation_branch = "bclabs-ai/validate/77-base1234"
        self.item.validation_commit_sha = "validation-commit"
        mocked_github.return_value = {"workflow_runs": []}
        with patch.object(self.item, "save"):
            result = inspect_isolated_validation(self.item)
        self.assertEqual(result["state"], "pending")
        self.assertEqual(self.item.validation_status, "pending")

    @patch("core.services.github_development._github")
    def test_successful_validation_is_recorded_and_temporary_ref_deleted(self, mocked_github):
        self.item.validation_branch = "bclabs-ai/validate/77-base1234"
        self.item.validation_commit_sha = "validation-commit"
        mocked_github.side_effect = [
            {"workflow_runs": [{
                "id": 901,
                "head_sha": "validation-commit",
                "head_branch": self.item.validation_branch,
                "event": "push",
                "status": "completed",
                "conclusion": "success",
                "html_url": "https://github.com/example/repo/actions/runs/901",
            }]},
            {},
        ]
        with patch.object(self.item, "save"):
            result = inspect_isolated_validation(self.item)
        self.assertEqual(result["state"], "success")
        self.assertEqual(self.item.validation_status, "success")
        self.assertEqual(self.item.validation_run_id, 901)
        self.assertIn("/git/refs/heads/", mocked_github.call_args_list[-1].args[2])
        self.assertEqual(mocked_github.call_args_list[-1].kwargs["method"], "DELETE")

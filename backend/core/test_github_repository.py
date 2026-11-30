import base64
import json
import os
from io import BytesIO
from unittest.mock import patch

from django.test import SimpleTestCase

from .services.github_repository import (
    GitHubRepositoryError,
    inspect_repository,
    parse_repository_url,
)


class GitHubRepositoryUrlTests(SimpleTestCase):
    def test_parses_https_repository_url_and_git_suffix(self):
        self.assertEqual(
            parse_repository_url("https://github.com/Example/PrivateRepo.git"),
            ("Example", "PrivateRepo"),
        )

    def test_rejects_non_github_hosts_and_non_https_urls(self):
        for value in (
            "http://github.com/example/repo",
            "https://github.example.com/example/repo",
            "https://github.com/example/repo/tree/main",
            "https://user@github.com/example/repo",
            "https://github.com:443/example/repo",
        ):
            with self.subTest(value=value), self.assertRaises(GitHubRepositoryError):
                parse_repository_url(value)


class GitHubRepositoryInspectionTests(SimpleTestCase):
    @staticmethod
    def response(payload):
        return BytesIO(json.dumps(payload).encode("utf-8"))

    @patch.dict(os.environ, {"GITHUB_TOKEN": "test-read-only-token"})
    @patch("core.services.github_repository.urlopen")
    def test_lists_repository_root_without_exposing_token(self, mocked_urlopen):
        mocked_urlopen.side_effect = [
            self.response({
                "full_name": "Example/PrivateRepo",
                "private": True,
                "default_branch": "main",
                "html_url": "https://github.com/Example/PrivateRepo",
                "description": "Private project",
            }),
            self.response([
                {"name": "backend", "path": "backend", "type": "dir", "size": 0},
                {"name": "README.md", "path": "README.md", "type": "file", "size": 120},
            ]),
        ]

        result = inspect_repository("https://github.com/Example/PrivateRepo")

        self.assertEqual(result["repository"], "Example/PrivateRepo")
        self.assertTrue(result["private"])
        self.assertEqual(result["default_branch"], "main")
        self.assertEqual(result["kind"], "directory")
        self.assertEqual([item["name"] for item in result["entries"]], ["backend", "README.md"])
        self.assertNotIn("test-read-only-token", json.dumps(result))
        request = mocked_urlopen.call_args_list[0].args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer test-read-only-token")

    @patch("core.services.github_repository.urlopen")
    def test_reads_utf8_text_file(self, mocked_urlopen):
        source = "print('hello from BC Labs')\n"
        encoded = base64.b64encode(source.encode("utf-8")).decode("ascii")
        mocked_urlopen.side_effect = [
            self.response({
                "full_name": "Example/Repo",
                "private": False,
                "default_branch": "main",
                "html_url": "https://github.com/Example/Repo",
            }),
            self.response({
                "type": "file",
                "name": "hello.py",
                "path": "hello.py",
                "sha": "abc123",
                "size": len(source),
                "content": encoded,
            }),
        ]

        result = inspect_repository("https://github.com/Example/Repo", path="hello.py")

        self.assertEqual(result["kind"], "file")
        self.assertEqual(result["content"], source)
        self.assertEqual(result["sha"], "abc123")

    @patch("core.services.github_repository.urlopen")
    def test_rejects_path_traversal_before_any_network_request(self, mocked_urlopen):
        with self.assertRaises(GitHubRepositoryError):
            inspect_repository("https://github.com/Example/Repo", path="../secrets.txt")
        with self.assertRaises(GitHubRepositoryError):
            inspect_repository("https://github.com/Example/Repo", path=r"backend\..\secrets.txt")
        with self.assertRaises(GitHubRepositoryError):
            inspect_repository("https://github.com/Example/Repo", path=".env")
        with self.assertRaises(GitHubRepositoryError):
            inspect_repository("https://github.com/Example/Repo", path="config/production.pem")

        self.assertEqual(mocked_urlopen.call_count, 0)

    @patch("core.services.github_repository.urlopen")
    def test_allows_dotfiles(self, mocked_urlopen):
        source = "SAFE=true\n"
        encoded = base64.b64encode(source.encode("utf-8")).decode("ascii")
        mocked_urlopen.side_effect = [
            self.response({
                "full_name": "Example/Repo",
                "private": False,
                "default_branch": "main",
                "html_url": "https://github.com/Example/Repo",
            }),
            self.response({
                "type": "file",
                "name": ".env.example",
                "path": ".env.example",
                "sha": "def456",
                "size": len(source),
                "content": encoded,
            }),
        ]

        result = inspect_repository("https://github.com/Example/Repo", path=".env.example")

        self.assertEqual(result["content"], source)


from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from .models import Project


class GitHubRepositoryInspectionAPITests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()
        self.staff_user = get_user_model()(username="chairman", is_staff=True)
        self.regular_user = get_user_model()(username="member", is_staff=False)
        self.project = Project(
            id=77,
            name="Inspection Test Project",
            slug="inspection-test-project",
            repository_url="https://github.com/Example/Repo",
            created_by_id=1,
        )

    @patch("core.github_views.inspect_repository")
    def test_staff_can_inspect_configured_project_repository(self, mocked_inspect):
        from django.urls import reverse

        # Use a lightweight in-memory model instance; the view only needs its configured fields.
        mocked_inspect.return_value = {
            "repository": "Example/Repo",
            "private": True,
            "default_branch": "main",
            "kind": "directory",
            "entries": [],
            "truncated": False,
        }
        self.client.force_authenticate(user=self.staff_user)
        with patch("core.github_views.Project.objects.get", return_value=self.project):
            response = self.client.get(reverse("github-repository-inspection"), {"project": 77})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["repository"], "Example/Repo")
        mocked_inspect.assert_called_once_with("https://github.com/Example/Repo", path="")

    def test_non_staff_user_is_denied(self):
        from django.urls import reverse

        self.client.force_authenticate(user=self.regular_user)
        response = self.client.get(reverse("github-repository-inspection"), {"project": 77})
        self.assertEqual(response.status_code, 403)

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Project
from .services.github_repository import GitHubRepositoryError, inspect_repository


class GitHubRepositoryInspectionView(APIView):
    """Staff-only, read-only access to a project's configured GitHub repository."""

    permission_classes = (permissions.IsAdminUser,)

    def get(self, request):
        project_id = request.query_params.get("project")
        if not project_id:
            return Response({"detail": "A project ID is required."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            project = Project.objects.get(pk=project_id)
        except (Project.DoesNotExist, ValueError, TypeError):
            return Response({"detail": "Project not found."}, status=status.HTTP_404_NOT_FOUND)
        if not project.repository_url:
            return Response(
                {"detail": "This project does not have a GitHub repository URL configured."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        path = request.query_params.get("path", "")
        if len(path) > 500:
            return Response({"detail": "Repository path is too long."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            result = inspect_repository(project.repository_url, path=path)
        except GitHubRepositoryError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(result)

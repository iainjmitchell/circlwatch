import requests

from circlwatch.model import project_slug


class CircleCIError(Exception):
    pass


class CircleCIClient:
    def __init__(self, token, base="https://circleci.com", session=None):
        if not token:
            raise CircleCIError(
                "No CircleCI token. Set CIRCLE_TOKEN or pass --token."
            )
        self._base = base.rstrip("/")
        self._session = session or requests.Session()
        self._session.headers.update({"Circle-Token": token})

    def followed_project_slugs(self):
        projects = self._get("/api/v1.1/projects")
        return [
            project_slug(
                project.get("vcs_type"),
                project["username"],
                project["reponame"],
            )
            for project in projects
        ]

    def pipelines(self, slug, limit=20):
        data = self._get(f"/api/v2/project/{slug}/pipeline")
        return data.get("items", [])[:limit]

    def workflows(self, pipeline_id):
        data = self._get(f"/api/v2/pipeline/{pipeline_id}/workflow")
        return data.get("items", [])

    def _get(self, path):
        response = self._session.get(f"{self._base}{path}", timeout=15)
        if response.status_code == 401:
            raise CircleCIError(
                "CircleCI rejected the token (401). Check CIRCLE_TOKEN."
            )
        if response.status_code >= 400:
            raise CircleCIError(f"HTTP {response.status_code}")
        return response.json()

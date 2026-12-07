import requests

from circlwatch.circleci import CircleCIClient
from circlwatch.cli import collect_rows, parse_args, resolve_slugs
from circlwatch.model import Status


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"status {self.status_code}")

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, routes):
        self.routes = routes
        self.headers = {}

    def get(self, url, timeout=None):
        for fragment, payload in self.routes.items():
            if fragment in url:
                return FakeResponse(payload)
        return FakeResponse({}, status=404)


def _client(routes):
    return CircleCIClient("token", session=FakeSession(routes))


def test_collect_rows_happy_path():
    routes = {
        "/api/v2/project/gh/acme/web/pipeline": {
            "items": [
                {"id": "p2", "number": 12, "vcs": {"branch": "main"}, "trigger": {"actor": {"login": "alice"}}},
                {"id": "p1", "number": 11, "vcs": {"branch": "dev"}, "trigger": {"actor": {"login": "bob"}}},
            ]
        },
        "/api/v2/pipeline/p2/workflow": {"items": [{"status": "success"}]},
        "/api/v2/pipeline/p1/workflow": {"items": [{"status": "running"}, {"status": "failed"}]},
    }
    rows = collect_rows(_client(routes), ["gh/acme/web"], 5)
    assert [(r.branch, r.status, r.actor, r.running, r.url) for r in rows] == [
        ("main", Status.SUCCESS, "alice", False, "https://app.circleci.com/pipelines/github/acme/web/12"),
        ("dev", Status.FAILED, "bob", False, "https://app.circleci.com/pipelines/github/acme/web/11"),
    ]


def test_collect_rows_running_keeps_last_result():
    routes = {
        "/api/v2/project/gh/acme/web/pipeline": {
            "items": [
                {"id": "p2", "number": 99, "vcs": {"branch": "main"}, "trigger": {"actor": {"login": "alice"}}},
                {"id": "p1", "number": 98, "vcs": {"branch": "main"}, "trigger": {"actor": {"login": "bob"}}},
            ]
        },
        "/api/v2/pipeline/p2/workflow": {"items": [{"status": "running"}]},
        "/api/v2/pipeline/p1/workflow": {"items": [{"status": "success"}]},
    }
    rows = collect_rows(_client(routes), ["gh/acme/web"], 5)
    assert [(r.status, r.actor, r.running, r.url) for r in rows] == [
        (Status.SUCCESS, "alice", True, "https://app.circleci.com/pipelines/github/acme/web/99"),
    ]


def test_collect_rows_uses_rerun_workflow_over_original_failure():
    routes = {
        "/api/v2/project/gh/acme/web/pipeline": {
            "items": [
                {"id": "p1", "number": 7, "vcs": {"branch": "main"}, "trigger": {"actor": {"login": "alice"}}},
            ]
        },
        "/api/v2/pipeline/p1/workflow": {
            "items": [
                {"name": "build", "status": "success", "created_at": "2026-01-01T00:10:00Z"},
                {"name": "build", "status": "failed", "created_at": "2026-01-01T00:00:00Z"},
            ]
        },
    }
    rows = collect_rows(_client(routes), ["gh/acme/web"], 5)
    assert [(r.status, r.running) for r in rows] == [(Status.SUCCESS, False)]


def test_collect_rows_caps_branches():
    items = [
        {"id": f"p{i}", "vcs": {"branch": f"b{i}"}} for i in range(5)
    ]
    routes = {"/api/v2/project/gh/acme/web/pipeline": {"items": items}}
    routes.update({f"/api/v2/pipeline/p{i}/workflow": {"items": [{"status": "success"}]} for i in range(5)})
    rows = collect_rows(_client(routes), ["gh/acme/web"], 2)
    assert [r.branch for r in rows] == ["b0", "b1"]


def test_collect_rows_restricts_to_branch_patterns():
    names = ["main", "feat/a", "dev", "feat/b"]
    items = [{"id": f"p{i}", "vcs": {"branch": name}} for i, name in enumerate(names)]
    routes = {"/api/v2/project/gh/acme/web/pipeline": {"items": items}}
    routes.update({f"/api/v2/pipeline/p{i}/workflow": {"items": [{"status": "success"}]} for i in range(4)})
    rows = collect_rows(_client(routes), ["gh/acme/web"], 5, ["main", "feat/*"])
    assert [r.branch for r in rows] == ["main", "feat/a", "feat/b"]


def test_collect_rows_branch_filter_applies_before_cap():
    names = ["dev", "other", "main"]
    items = [{"id": f"p{i}", "vcs": {"branch": name}} for i, name in enumerate(names)]
    routes = {"/api/v2/project/gh/acme/web/pipeline": {"items": items}}
    routes.update({f"/api/v2/pipeline/p{i}/workflow": {"items": [{"status": "success"}]} for i in range(3)})
    rows = collect_rows(_client(routes), ["gh/acme/web"], 1, ["main"])
    assert [r.branch for r in rows] == ["main"]


def test_parse_args_branch_filter_defaults_to_none():
    assert parse_args(["gh/acme/web"]).branch is None


def test_parse_args_branch_filter_is_repeatable():
    args = parse_args(["gh/acme/web", "--branch", "main", "-B", "feat/*"])
    assert args.branch == ["main", "feat/*"]


def test_collect_rows_reports_project_error():
    rows = collect_rows(_client({}), ["gh/acme/missing"], 5)
    assert len(rows) == 1
    assert rows[0].status == Status.UNKNOWN
    assert rows[0].branch == "error: HTTP 404"


def test_resolve_slugs_expands_globs_via_followed_projects():
    routes = {
        "/api/v1.1/projects": [
            {"vcs_type": "github", "username": "acme", "reponame": "web"},
            {"vcs_type": "github", "username": "acme", "reponame": "api"},
            {"vcs_type": "github", "username": "other", "reponame": "x"},
        ]
    }
    slugs = resolve_slugs(_client(routes), ["gh/acme/*"])
    assert slugs == ["gh/acme/web", "gh/acme/api"]


def test_resolve_slugs_passes_literals_without_network():
    slugs = resolve_slugs(_client({}), ["gh/acme/web"])
    assert slugs == ["gh/acme/web"]

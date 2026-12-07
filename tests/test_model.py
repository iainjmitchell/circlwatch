import pytest

from circlwatch.model import (
    Status,
    aggregate_status,
    build_pipeline_url,
    filter_branches,
    is_glob,
    latest_workflows,
    match_projects,
    pipeline_actor,
    pipelines_per_branch,
    project_slug,
    resolve_state,
)


@pytest.mark.parametrize(
    "pipeline, expected",
    [
        ({"trigger": {"actor": {"login": "alice"}}}, "alice"),
        ({"trigger": {"actor": {}}}, "unknown"),
        ({"trigger": {}}, "unknown"),
        ({}, "unknown"),
    ],
)
def test_pipeline_actor(pipeline, expected):
    assert pipeline_actor(pipeline) == expected


@pytest.mark.parametrize(
    "vcs_type, username, reponame, expected",
    [
        ("github", "acme", "web", "gh/acme/web"),
        ("bitbucket", "acme", "web", "bb/acme/web"),
        ("circleci", "acme", "web", "circleci/acme/web"),
    ],
)
def test_project_slug(vcs_type, username, reponame, expected):
    assert project_slug(vcs_type, username, reponame) == expected


@pytest.mark.parametrize(
    "slug, number, expected",
    [
        ("gh/acme/web", 42, "https://app.circleci.com/pipelines/github/acme/web/42"),
        ("bb/acme/web", 7, "https://app.circleci.com/pipelines/bitbucket/acme/web/7"),
        ("gh/acme/sub/repo", 1, "https://app.circleci.com/pipelines/github/acme/sub/repo/1"),
    ],
)
def test_build_pipeline_url(slug, number, expected):
    assert build_pipeline_url(slug, number) == expected


@pytest.mark.parametrize(
    "pattern, expected",
    [
        ("gh/acme/web", False),
        ("gh/acme/*", True),
        ("gh/acme/web-?", True),
        ("gh/acme/[wp]eb", True),
    ],
)
def test_is_glob(pattern, expected):
    assert is_glob(pattern) == expected


@pytest.mark.parametrize(
    "patterns, known, expected",
    [
        (["gh/acme/web"], [], ["gh/acme/web"]),
        (
            ["gh/acme/*"],
            ["gh/acme/web", "gh/acme/api", "gh/other/x"],
            ["gh/acme/web", "gh/acme/api"],
        ),
        (["gh/acme/web", "gh/acme/web"], [], ["gh/acme/web"]),
        (
            ["gh/acme/*", "gh/acme/web"],
            ["gh/acme/web", "gh/acme/api"],
            ["gh/acme/web", "gh/acme/api"],
        ),
        (["bb/*/svc"], ["bb/team/svc", "gh/team/svc"], ["bb/team/svc"]),
    ],
)
def test_match_projects(patterns, known, expected):
    assert match_projects(patterns, known) == expected


def _pipeline(pid, branch=None, tag=None):
    vcs = {}
    if branch is not None:
        vcs["branch"] = branch
    if tag is not None:
        vcs["tag"] = tag
    return {"id": pid, "vcs": vcs}


@pytest.mark.parametrize(
    "pipelines, expected",
    [
        ([], {}),
        ([_pipeline("1", branch="main")], {"main": ["1"]}),
        (
            [_pipeline("2", branch="main"), _pipeline("1", branch="main")],
            {"main": ["2", "1"]},
        ),
        (
            [
                _pipeline("3", branch="main"),
                _pipeline("2", branch="dev"),
                _pipeline("1", branch="main"),
            ],
            {"main": ["3", "1"], "dev": ["2"]},
        ),
        ([_pipeline("1", tag="v1.0")], {"v1.0": ["1"]}),
        ([_pipeline("1")], {}),
    ],
)
def test_pipelines_per_branch(pipelines, expected):
    result = pipelines_per_branch(pipelines)
    assert {ref: [p["id"] for p in ps] for ref, ps in result.items()} == expected


@pytest.mark.parametrize(
    "branches, patterns, expected",
    [
        (["main", "dev"], None, ["main", "dev"]),
        (["main", "dev"], [], ["main", "dev"]),
        (["main", "dev"], ["main"], ["main"]),
        (["main", "feat/a", "feat/b", "dev"], ["feat/*"], ["feat/a", "feat/b"]),
        (["main", "dev", "release"], ["release", "main"], ["main", "release"]),
        (["main"], ["nope"], []),
    ],
)
def test_filter_branches(branches, patterns, expected):
    grouped = {branch: [branch] for branch in branches}
    assert list(filter_branches(grouped, patterns)) == expected


@pytest.mark.parametrize(
    "statuses, expected",
    [
        ([], (Status.UNKNOWN, False)),
        ([Status.SUCCESS], (Status.SUCCESS, False)),
        ([Status.FAILED], (Status.FAILED, False)),
        ([Status.CANCELED], (Status.CANCELED, False)),
        ([Status.NOT_RUN], (Status.NOT_RUN, False)),
        ([Status.RUNNING, Status.SUCCESS], (Status.SUCCESS, True)),
        ([Status.RUNNING, Status.FAILED], (Status.FAILED, True)),
        ([Status.FAILING, Status.SUCCESS], (Status.SUCCESS, True)),
        ([Status.ON_HOLD, Status.FAILED], (Status.FAILED, True)),
        ([Status.RUNNING, Status.RUNNING], (Status.RUNNING, True)),
        ([Status.RUNNING], (Status.RUNNING, True)),
    ],
)
def test_resolve_state(statuses, expected):
    assert resolve_state(statuses) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ([], Status.UNKNOWN),
        (["success"], Status.SUCCESS),
        (["success", "success"], Status.SUCCESS),
        (["success", "running"], Status.RUNNING),
        (["success", "failed"], Status.FAILED),
        (["running", "failed"], Status.FAILED),
        (["error"], Status.FAILED),
        (["unauthorized"], Status.FAILED),
        (["failing", "running"], Status.FAILING),
        (["on_hold", "success"], Status.ON_HOLD),
        (["canceled", "success"], Status.CANCELED),
        (["not_run"], Status.NOT_RUN),
        (["mystery-status"], Status.UNKNOWN),
        (["failed", "failing", "running", "success"], Status.FAILED),
    ],
)
def test_aggregate_status(raw, expected):
    assert aggregate_status(raw) == expected


@pytest.mark.parametrize(
    "workflows, expected",
    [
        ([], []),
        (
            [{"name": "build", "status": "success", "created_at": "2026-01-01T00:00:00Z"}],
            [{"name": "build", "status": "success", "created_at": "2026-01-01T00:00:00Z"}],
        ),
        (
            [
                {"name": "build", "status": "failed", "created_at": "2026-01-01T00:00:00Z"},
                {"name": "build", "status": "success", "created_at": "2026-01-01T00:10:00Z"},
            ],
            [{"name": "build", "status": "success", "created_at": "2026-01-01T00:10:00Z"}],
        ),
        (
            [
                {"name": "build", "status": "running", "created_at": "2026-01-01T00:10:00Z"},
                {"name": "build", "status": "failed", "created_at": "2026-01-01T00:00:00Z"},
            ],
            [{"name": "build", "status": "running", "created_at": "2026-01-01T00:10:00Z"}],
        ),
        (
            [
                {"name": "build", "status": "success", "created_at": "2026-01-01T00:00:00Z"},
                {"name": "deploy", "status": "failed", "created_at": "2026-01-01T00:00:00Z"},
            ],
            [
                {"name": "build", "status": "success", "created_at": "2026-01-01T00:00:00Z"},
                {"name": "deploy", "status": "failed", "created_at": "2026-01-01T00:00:00Z"},
            ],
        ),
        (
            [{"status": "success"}, {"status": "failed"}],
            [{"status": "success"}, {"status": "failed"}],
        ),
    ],
)
def test_latest_workflows(workflows, expected):
    assert latest_workflows(workflows) == expected

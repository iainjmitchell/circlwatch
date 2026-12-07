from enum import Enum
from fnmatch import fnmatch


class Status(Enum):
    FAILED = "failed"
    FAILING = "failing"
    RUNNING = "running"
    ON_HOLD = "on_hold"
    CANCELED = "canceled"
    SUCCESS = "success"
    NOT_RUN = "not_run"
    UNKNOWN = "unknown"


_RAW_TO_STATUS = {
    "success": Status.SUCCESS,
    "running": Status.RUNNING,
    "not_run": Status.NOT_RUN,
    "failed": Status.FAILED,
    "error": Status.FAILED,
    "unauthorized": Status.FAILED,
    "failing": Status.FAILING,
    "on_hold": Status.ON_HOLD,
    "canceled": Status.CANCELED,
}

_PRECEDENCE = [
    Status.FAILED,
    Status.FAILING,
    Status.RUNNING,
    Status.ON_HOLD,
    Status.CANCELED,
    Status.SUCCESS,
    Status.NOT_RUN,
    Status.UNKNOWN,
]

_GLOB_CHARS = set("*?[")

_VCS_SHORT = {"github": "gh", "bitbucket": "bb"}
_VCS_LONG = {"gh": "github", "bb": "bitbucket"}


def project_slug(vcs_type, username, reponame):
    return f"{_VCS_SHORT.get(vcs_type, vcs_type)}/{username}/{reponame}"


def build_pipeline_url(slug, number):
    vcs, org, repo = slug.split("/", 2)
    return (
        f"https://app.circleci.com/pipelines/"
        f"{_VCS_LONG.get(vcs, vcs)}/{org}/{repo}/{number}"
    )


def is_glob(pattern):
    return any(char in _GLOB_CHARS for char in pattern)


def match_projects(patterns, known_slugs):
    matched = []
    for pattern in patterns:
        if is_glob(pattern):
            matched.extend(slug for slug in known_slugs if fnmatch(slug, pattern))
        else:
            matched.append(pattern)
    return _deduped(matched)


def pipeline_ref(pipeline):
    vcs = pipeline.get("vcs", {})
    return vcs.get("branch") or vcs.get("tag")


def pipeline_actor(pipeline):
    return pipeline.get("trigger", {}).get("actor", {}).get("login") or "unknown"


def pipelines_per_branch(pipelines):
    grouped = {}
    for pipeline in pipelines:
        ref = pipeline_ref(pipeline)
        if ref is not None:
            grouped.setdefault(ref, []).append(pipeline)
    return grouped


def filter_branches(grouped, patterns):
    if not patterns:
        return grouped
    return {
        branch: pipelines
        for branch, pipelines in grouped.items()
        if any(fnmatch(branch, pattern) for pattern in patterns)
    }


_TERMINAL = {Status.SUCCESS, Status.FAILED, Status.CANCELED}
_IN_PROGRESS = {Status.RUNNING, Status.FAILING, Status.ON_HOLD}


def is_terminal(status):
    return status in _TERMINAL


def is_in_progress(status):
    return status in _IN_PROGRESS


def resolve_state(statuses):
    running = bool(statuses) and is_in_progress(statuses[0])
    for status in statuses:
        if is_terminal(status):
            return status, running
    return (statuses[0] if statuses else Status.UNKNOWN), running


def latest_workflows(workflows):
    latest = {}
    for index, workflow in enumerate(workflows):
        key = workflow.get("name") or index
        current = latest.get(key)
        if current is None or workflow.get("created_at", "") > current.get(
            "created_at", ""
        ):
            latest[key] = workflow
    return list(latest.values())


def aggregate_status(raw_statuses):
    present = {_RAW_TO_STATUS.get(raw, Status.UNKNOWN) for raw in raw_statuses}
    for candidate in _PRECEDENCE:
        if candidate in present:
            return candidate
    return Status.UNKNOWN


def _deduped(items):
    seen = set()
    result = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result

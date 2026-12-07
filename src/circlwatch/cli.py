import argparse
import os
import time
from datetime import datetime

from rich.console import Console
from rich.live import Live

from circlwatch.circleci import CircleCIClient, CircleCIError
from circlwatch.model import (
    Status,
    aggregate_status,
    build_pipeline_url,
    filter_branches,
    is_glob,
    is_terminal,
    latest_workflows,
    match_projects,
    pipeline_actor,
    pipelines_per_branch,
    resolve_state,
)
from circlwatch.render import Row, build_screen

_LOOKBACK = 5


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="circlwatch",
        description="A terminal build radiator for CircleCI.",
    )
    parser.add_argument(
        "patterns",
        nargs="+",
        metavar="PATTERN",
        help="project slugs (gh/org/repo) or name globs (gh/org/*)",
    )
    parser.add_argument(
        "-n",
        "--interval",
        type=int,
        default=30,
        help="seconds between refreshes (default: 30)",
    )
    parser.add_argument(
        "-b",
        "--branches",
        type=int,
        default=5,
        help="max branches shown per project (default: 5)",
    )
    parser.add_argument(
        "-B",
        "--branch",
        action="append",
        metavar="BRANCH",
        help="only show branches matching this name or glob (repeatable)",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("CIRCLE_TOKEN"),
        help="CircleCI API token (default: $CIRCLE_TOKEN)",
    )
    parser.add_argument(
        "--base",
        default="https://circleci.com",
        help="CircleCI base URL (default: https://circleci.com)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="render a single snapshot and exit",
    )
    return parser.parse_args(argv)


def resolve_slugs(client, patterns):
    known = client.followed_project_slugs() if any(map(is_glob, patterns)) else []
    return match_projects(patterns, known)


def collect_rows(client, slugs, max_branches, branch_patterns=None):
    rows = []
    for slug in slugs:
        try:
            rows.extend(_project_rows(client, slug, max_branches, branch_patterns))
        except Exception as error:
            rows.append(Row(slug, _short(error), Status.UNKNOWN, "", False))
    return rows


def main(argv=None):
    args = parse_args(argv)
    console = Console()
    try:
        client = CircleCIClient(args.token, base=args.base)
        slugs = resolve_slugs(client, args.patterns)
    except CircleCIError as error:
        console.print(f"[red]{error}[/red]")
        return 2
    if not slugs:
        console.print("[yellow]No projects matched your patterns.[/yellow]")
        return 1
    if args.once:
        rows = collect_rows(client, slugs, args.branches, args.branch)
        console.print(build_screen(rows, datetime.now(), args.interval))
        return 0
    _run_live(console, client, slugs, args)
    return 0


def _project_rows(client, slug, max_branches, branch_patterns):
    grouped = filter_branches(
        pipelines_per_branch(client.pipelines(slug)), branch_patterns
    )
    rows = []
    for branch, pipelines in list(grouped.items())[:max_branches]:
        status, running, chosen = _branch_result(client, pipelines)
        link_pipeline = pipelines[0] if running else chosen
        rows.append(
            Row(
                slug,
                branch,
                status,
                pipeline_actor(pipelines[0]),
                running,
                _url(slug, link_pipeline),
            )
        )
    if not rows:
        rows.append(Row(slug, "—", Status.NOT_RUN, "", False))
    return rows


def _branch_result(client, pipelines):
    statuses = []
    chosen = pipelines[0]
    for pipeline in pipelines[:_LOOKBACK]:
        status = aggregate_status(
            [
                w.get("status")
                for w in latest_workflows(client.workflows(pipeline["id"]))
            ]
        )
        statuses.append(status)
        if is_terminal(status):
            chosen = pipeline
            break
    status, running = resolve_state(statuses)
    return status, running, chosen


def _url(slug, pipeline):
    number = pipeline.get("number")
    return build_pipeline_url(slug, number) if number is not None else ""


def _run_live(console, client, slugs, args):
    with Live(console=console, screen=True, refresh_per_second=12.5) as live:
        try:
            while True:
                rows = collect_rows(client, slugs, args.branches, args.branch)
                live.update(build_screen(rows, datetime.now(), args.interval))
                time.sleep(args.interval)
        except KeyboardInterrupt:
            pass


def _short(error):
    if isinstance(error, CircleCIError):
        return f"error: {error}"
    return f"error: {type(error).__name__}"

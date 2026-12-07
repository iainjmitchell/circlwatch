# circlwatch

A terminal build radiator for [CircleCI](https://circleci.com). It shows the
latest pipeline status, per branch, for the projects you care about — as a
live, auto-refreshing wallboard right in your terminal.

Each branch is a solid colour-filled block, stacked top to bottom so it fits
a narrow `tmux` pane down the side of your screen. The colour always reflects
the **last completed build** on that branch (green = passed, red = failed,
grey = anything else: canceled, not run, or not yet finished). A pipeline that
is currently in progress doesn't
change the colour — instead the block grows a `building` spinner, so you can
see at a glance that the last build passed *and* a new one is on the way.

```
╭────────────────────────╮
│      CODE-TRIAGE        │   green — last build passed,
│        [main]           │           new pipeline running
│     @iainjmitchell      │
│      ⠦ building         │
╰────────────────────────╯
╭────────────────────────╮
│      CODE-TRIAGE        │   red — last build failed
│    [feat/aFeature]      │
│         @bob            │
╰────────────────────────╯
 refreshed 12:01:08  ·  every 30s  ·  Ctrl-C to quit
```

Each block shows the repo name, the `[branch]`, `@who` triggered the latest
pipeline on that branch, and the URL of that build on CircleCI. Most terminals
let you Cmd+click the URL to open it (when it fits on one line — in a very
narrow pane it wraps and may not be clickable).

## Install

Requires Python 3.9+.

```sh
pip install -e .
```

## Authenticate

Create a personal API token in CircleCI (User Settings → Personal API Tokens)
and expose it as an environment variable:

```sh
export CIRCLE_TOKEN=xxxxxxxxxxxxxxxxxxxx
```

## Usage

Pass one or more project slugs or globs. A slug is `vcs/org/repo`, where `vcs`
is `gh` (GitHub) or `bb` (Bitbucket).

```sh
# Exact projects
circlwatch gh/acme/web gh/acme/api

# Every project in an org (matched against the projects you follow)
circlwatch 'gh/acme/*'

# Faster refresh, more branches per project
circlwatch 'gh/acme/*' --interval 10 --branches 8

# Only main and feature branches
circlwatch 'gh/acme/*' --branch main --branch 'feat/*'

# One-off snapshot instead of a live dashboard
circlwatch gh/acme/web --once
```

Globs are matched against the projects your token follows (via CircleCI's
v1.1 `projects` endpoint, since the v2 API has no "list projects" route).
Exact slugs need no enumeration and work even without that endpoint.

| Flag | Default | Meaning |
| --- | --- | --- |
| `-n`, `--interval` | `30` | Seconds between refreshes |
| `-b`, `--branches` | `5` | Max branches shown per project (most recently active first) |
| `-B`, `--branch` | all | Only show branches matching this name or glob (repeatable) |
| `--token` | `$CIRCLE_TOKEN` | CircleCI personal API token |
| `--base` | `https://circleci.com` | CircleCI base URL |
| `--once` | off | Render a single snapshot and exit |

## Develop

```sh
pip install -e ".[dev]"
pytest
```

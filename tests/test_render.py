import io

import pytest
from rich.console import Console

from circlwatch.model import Status
from circlwatch.render import Row, build_panel

URL = "https://app.circleci.com/pipelines/github/acme/web/7"


def _rendered(row):
    console = Console(file=io.StringIO(), force_terminal=True, width=40)
    console.print(build_panel(row))
    return console.file.getvalue()


@pytest.mark.parametrize(
    "status, running, shows_url",
    [
        (Status.SUCCESS, False, False),
        (Status.NOT_RUN, False, False),
        (Status.CANCELED, False, False),
        (Status.FAILED, False, True),
        (Status.SUCCESS, True, True),
        (Status.FAILED, True, True),
    ],
)
def test_url_shown_only_when_failed_or_running(status, running, shows_url):
    output = _rendered(Row("gh/acme/web", "main", status, "alice", running, URL))
    assert (URL in output) == shows_url

from dataclasses import dataclass

from rich.align import Align
from rich.console import Group
from rich.panel import Panel
from rich.spinner import Spinner
from rich.text import Text

from circlwatch.model import Status


@dataclass
class Row:
    project: str
    branch: str
    status: Status
    actor: str
    running: bool = False
    url: str = ""


_STATUS_FILL = {
    Status.SUCCESS: "green",
    Status.FAILED: "red",
}


def build_panel(row):
    fill = _STATUS_FILL.get(row.status, "grey50")
    name = Text(_repo(row.project).upper(), style="bold", justify="center")
    detail = Text("\n".join(_detail_lines(row)), justify="center")
    body = [Align.center(name)]
    if detail.plain:
        body.append(Align.center(detail))
    if row.running:
        body.append(Align.center(Spinner("dots", text="building", style="black")))
    if row.url and (row.running or row.status == Status.FAILED):
        body.append(Align.center(Text(row.url, style=f"underline link {row.url}")))
    return Panel(
        Align.center(Group(*body), vertical="middle"),
        style=f"black on {fill}",
        border_style="black",
        padding=(1, 2),
        expand=True,
    )


def _detail_lines(row):
    lines = []
    if row.branch:
        lines.append(f"[{row.branch}]")
    if row.actor:
        lines.append(f"@{row.actor}")
    return lines


def build_screen(rows, refreshed_at, interval, message=None):
    parts = [build_panel(row) for row in rows]
    if message:
        parts.append(Text(message, style="yellow", justify="center"))
    parts.append(
        Text(
            f"refreshed {refreshed_at:%H:%M:%S}  ·  every {interval}s  ·  Ctrl-C to quit",
            style="dim",
            justify="center",
        )
    )
    return Group(*parts)


def _repo(slug):
    return slug.rsplit("/", 1)[-1]

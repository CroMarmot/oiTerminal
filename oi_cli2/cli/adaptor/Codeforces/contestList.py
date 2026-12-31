from datetime import UTC, datetime, timedelta

from codeforces_core.contest_list import ContestList

# from tests.mock.MockHttpUtil import MockHttpUtil
from rich.console import Console
from rich.style import Style
from rich.table import Table

from oi_cli2.utils.fetchStatus import FetchStatus

time_fmt = "%b/%d/%Y %H:%M"


def _format_fetch_status(status: FetchStatus | None) -> str:
  if status is None or status.total == 0:
    return "-"
  if status.complete:
    return f"[green]Complete ({status.succeeded}/{status.total})"
  if status.succeeded == 0:
    return f"[red]Failed (0/{status.total})"
  return f"[yellow]Partial ({status.succeeded}/{status.total})"


def print_data(cl: ContestList, fetch_statuses: dict[str, FetchStatus] | None = None) -> None:
  fetch_statuses = fetch_statuses or {}
  # print(html)
  cur = cl.upcomming
  his = cl.history
  console = Console()

  table = Table(title="Current or upcoming contests")
  table.add_column("Name", style="cyan", no_wrap=False)
  # table.add_column("Writers", style="magenta")
  table.add_column("Start")
  table.add_column("Length")
  table.add_column("Before Start")
  table.add_column("Participants")
  table.add_column("Registered")
  table.add_column("Id", style="magenta")
  table.add_column("Fetched")

  for item in cur:
    start_time = datetime.fromtimestamp(item.start, tz=UTC).astimezone()
    timediff = start_time - datetime.now().astimezone()
    if not item.participants:  # 未开放注册
      bgcolor = None
      registered = ""
    elif item.registered:  # 已注册
      bgcolor = "dark_green"
      registered = "Yes"
    else:  # 开放注册,未注册
      bgcolor = "grey30"
      registered = "No"
    table.add_row(
        item.title,
        # item["writers"],  # tds[1].get_text().strip(),
        # https://strftime.org/
        # Jan/27/2022 17:35 tds[2].get_text().strip(),
        start_time.strftime(time_fmt),
        item.length,  # tds[3].get_text().strip(),
        str(timedelta(days=timediff.days, seconds=timediff.seconds)) if timediff.days >= 0 else "Started",
        item.participants,  # tds[5].get_text().strip(),
        registered,
        str(item.id),  # tds[5].get_text().strip(),
        _format_fetch_status(fetch_statuses.get(str(item.id))),
        style=Style(bgcolor=bgcolor))

  console.print(table)

  # history
  table = Table(title="History contests (Recent 10)")
  table.add_column("Name", style="cyan", no_wrap=False)
  # table.add_column("Writers", style="magenta")
  table.add_column("Start")
  table.add_column("Length")
  table.add_column("Participants")
  table.add_column("Id", style="magenta")
  table.add_column("Fetched")

  for i in range(min(10, len(his))):
    item = his[i]
    table.add_row(
        item.title,  # tds[0].get_text().strip(),
        # item["writers"],  # tds[1].get_text().strip(),
        # https://strftime.org/
        # Jan/27/2022 17:35 tds[2].get_text().strip(),
        datetime.fromtimestamp(item.start, tz=UTC).astimezone().strftime(time_fmt),
        item.length,  # tds[3].get_text().strip(),
        item.participants,  # tds[5].get_text().strip(),
        str(item.id),  # tds[5].get_text().strip(),
        _format_fetch_status(fetch_statuses.get(str(item.id))),
    )

  console.print(table)

import ast
import json
from datetime import timedelta
from pathlib import Path

import pytest

from hephaestus import desk as desk_module
from hephaestus import model, storage
from hephaestus.desk import FixItDesk
from hephaestus.model import ReadOnlyTicketError, Ticket, TicketNotFoundError
from hephaestus.storage import (
    ConfigError,
    JsonReportStorage,
    MemoryReportStorage,
    load_config,
)
from tests.conftest import FakeClock


@pytest.mark.parametrize("status", ["Open", "Acknowledged", "Closed", "Archived"])
@pytest.mark.parametrize("closed", [False, True])
def test_ticket_round_trip(clock: FakeClock, status: str, closed: bool) -> None:
    ticket = Ticket(
        1, "Broken light", "lights_signs", status, clock(), clock() if closed else None
    )
    assert Ticket.from_dict(ticket.to_dict()) == ticket
    assert ticket.is_open == (status in ("Open", "Acknowledged"))


def test_report_and_status(desk: FixItDesk, clock: FakeClock) -> None:
    ticket = desk.report("Broken light", "lights_signs")
    assert ticket.ticket_id == 11
    assert ticket.created_at == clock()
    clock.now += timedelta(days=1)
    assert desk.set_status(11, "Closed").closed_at == clock()
    first_closure = ticket.closed_at
    clock.now += timedelta(days=1)
    assert desk.set_status(11, "Closed").closed_at == first_closure
    assert desk.set_status(11, "Acknowledged").closed_at is None
    assert desk.set_status(11, "Closed").closed_at == clock()
    assert desk.set_status(11, "Open").closed_at is None
    with pytest.raises(ReadOnlyTicketError):
        desk.set_status(10, "Closed")
    with pytest.raises(TicketNotFoundError):
        desk.set_status(999, "Closed")


def test_list(desk: FixItDesk, clock: FakeClock) -> None:
    first = desk.report("Pothole", "streets")
    second = desk.report("Another hole", "streets")
    clock.now += timedelta(days=1)
    third = desk.report("Broken light", "lights_signs")
    desk.set_status(first.ticket_id, "Closed")
    assert desk.list_tickets(limit=2) == [third, second]
    assert desk.list_tickets(department="streets", status="Open") == [second]
    assert desk.list_tickets(department="trees_parks") == []


def test_json_restart(tmp_path: Path, clock: FakeClock) -> None:
    path = tmp_path / "reports.json"
    storage = JsonReportStorage(path)
    assert storage.load() == []
    desk = FixItDesk(storage, clock)
    archive = Ticket(20, "", "trash", "Archived", clock())
    desk.load_archive([archive])
    ticket = desk.report("Missed bin", "trash")
    desk.set_status(ticket.ticket_id, "Closed")
    assert [row["ticket_id"] for row in json.loads(path.read_text())] == [21]
    restarted = FixItDesk(JsonReportStorage(path), clock)
    restarted.load_archive([archive])
    restarted.load_reports()
    assert restarted.get(21) == ticket
    assert restarted.report("Another bin", "trash").ticket_id == 22


@pytest.mark.parametrize("contents", ["{bad", "{}", "null"])
def test_corrupt_storage(tmp_path: Path, capsys, contents: str) -> None:
    path = tmp_path / "reports.json"
    path.write_text(contents)
    assert JsonReportStorage(path).load() == []
    assert str(path) in capsys.readouterr().err


def test_memory_copies() -> None:
    storage = MemoryReportStorage()
    records = [{"description": "Original"}]
    storage.save(records)
    records[0]["description"] = "Changed"
    loaded = storage.load()
    loaded[0]["description"] = "Changed again"
    assert storage.load() == [{"description": "Original"}]


@pytest.mark.parametrize("contents", [None, "{bad", "[]", "{}"])
def test_bad_config(tmp_path: Path, contents: str | None) -> None:
    path = tmp_path / "config.json"
    if contents is not None:
        path.write_text(contents)
    with pytest.raises(ConfigError, match=str(path)):
        load_config(path)


def test_config(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "archive_file": "a",
                "departments_file": "d",
                "reports_file": "r",
            }
        )
    )
    assert load_config(path).reports_file == "r"


@pytest.mark.parametrize("module", [model, storage, desk_module])
def test_core_imports(module) -> None:
    forbidden = {"pandas", "numpy", "plotly", "fastapi", "pydantic"}
    tree = ast.parse(Path(module.__file__).read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(
                alias.name.split(".")[0] not in forbidden for alias in node.names
            )
        elif isinstance(node, ast.ImportFrom):
            assert (node.module or "").split(".")[0] not in forbidden

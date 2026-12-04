from datetime import timedelta

import pandas as pd
import pytest

from hephaestus.analytics import (
    department_summary,
    read_archive,
    read_departments,
    seasonal_peers,
    summary,
    tickets_frame,
)
from hephaestus.charts import dashboard_html, sla_figure
from hephaestus.model import Ticket
from tests.conftest import FakeClock


def test_summary(departments: pd.DataFrame, clock: FakeClock) -> None:
    tickets = [
        Ticket(1, "", "trash", "Closed", clock(), clock() + timedelta(days=2)),
        Ticket(
            2,
            "Late",
            "trash",
            "Archived",
            clock(),
            clock() + timedelta(days=2, seconds=1),
        ),
        Ticket(3, "Open", "trash", "Open", clock(), source="web"),
        Ticket(4, "Unknown date", "trash", "Archived", clock()),
    ]
    frame = tickets_frame([ticket.to_dict() for ticket in tickets], departments)
    stats = summary(frame, departments)
    assert stats["total"] == 4
    assert stats["open"] == 1
    assert stats["web_reports"] == 1
    assert stats["missing_description_share"] == 0.25
    trash = stats["by_department"][0]
    assert trash["sla_days"] == 2
    assert trash["closed_with_date"] == 2
    assert trash["on_time_share"] == 0.5
    assert trash["median_days_to_close"] == pytest.approx(2 + 0.5 / 86400)
    assert all(row["tickets"] == 0 for row in stats["by_department"][1:])
    assert all(row["on_time_share"] is None for row in stats["by_department"][1:])


def test_seasonal_peers(departments: pd.DataFrame, clock: FakeClock) -> None:
    records = [
        Ticket(1, "", "trash", "Open", clock()).to_dict(),
        Ticket(2, "", "streets", "Open", clock()).to_dict(),
        Ticket(3, "", "trees_parks", "Open", clock().replace(month=7)).to_dict(),
    ]
    frame = tickets_frame(records, departments)
    assert seasonal_peers(frame) == {
        "trash": ("streets", 1.0),
        "streets": ("trash", 1.0),
    }
    assert seasonal_peers(frame.iloc[:1]) == {}


def test_empty_summary_and_chart(departments: pd.DataFrame) -> None:
    frame = tickets_frame([], departments)
    stats = summary(frame, departments)
    assert stats["total"] == 0
    assert stats["missing_description_share"] == 0
    assert len(stats["by_department"]) == 5
    assert seasonal_peers(frame) == {}
    html = dashboard_html(department_summary(frame, departments))
    assert "No closing dates are available" in html


def test_chart(departments: pd.DataFrame, clock: FakeClock) -> None:
    records = [
        Ticket(1, "", "trash", "Closed", clock(), clock()).to_dict(),
        Ticket(
            2, "", "streets", "Closed", clock(), clock() + timedelta(days=6)
        ).to_dict(),
    ]
    stats = department_summary(tickets_frame(records, departments), departments)
    figure = sla_figure(stats)
    assert list(figure.data[0]["y"]) == ["Streets & Sidewalks", "Trash & Recycling"]
    assert figure.layout.xaxis.range == (0, 1)
    assert figure.layout.xaxis.tickformat == ".0%"
    assert "100%" in figure.layout.title.text
    assert "0%" in figure.layout.title.text


def test_archive_baseline() -> None:
    from hephaestus.storage import load_config

    config = load_config("config.json")
    tickets = read_archive(config.archive_file)
    departments = read_departments(config.departments_file)
    stats = summary(
        tickets_frame([t.to_dict() for t in tickets], departments), departments
    )
    assert stats["total"] == 6000
    assert stats["open"] == 64
    assert max(t.ticket_id for t in tickets) == 23144080
    rows = {row["department"]: row for row in stats["by_department"]}
    assert rows["trash"]["tickets"] == 2170
    assert rows["trash"]["on_time_share"] == pytest.approx(0.799, abs=0.001)
    assert rows["trees_parks"]["seasonal_peer"] == "nuisance"
    assert rows["trees_parks"]["seasonal_similarity"] == 0.965

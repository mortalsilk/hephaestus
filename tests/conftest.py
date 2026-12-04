"""Small offline fixtures with an adjustable clock."""

from collections.abc import Iterator
from datetime import UTC, datetime

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from hephaestus.api import app, get_departments, get_desk
from hephaestus.desk import FixItDesk
from hephaestus.model import Ticket
from hephaestus.storage import MemoryReportStorage


class FakeClock:
    def __init__(self) -> None:
        self.now = datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def desk(clock: FakeClock) -> FixItDesk:
    desk = FixItDesk(MemoryReportStorage(), clock)
    desk.load_archive([Ticket(10, "", "trash", "Open", clock())])
    return desk


@pytest.fixture(scope="session")
def departments() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "department": [
                "trash",
                "streets",
                "nuisance",
                "trees_parks",
                "lights_signs",
            ],
            "display_name": [
                "Trash & Recycling",
                "Streets & Sidewalks",
                "Nuisance & Safety",
                "Trees & Parks",
                "Lights & Signs",
            ],
            "sla_days": [2.0, 5.0, 5.0, 10.0, 14.0],
        }
    )


@pytest.fixture
def client(desk: FixItDesk, departments: pd.DataFrame) -> Iterator[TestClient]:
    app.dependency_overrides[get_desk] = lambda: desk
    app.dependency_overrides[get_departments] = lambda: departments
    # This form skips production startup and uses only the overridden data.
    client = TestClient(app)
    try:
        yield client
    finally:
        client.close()
        app.dependency_overrides.clear()

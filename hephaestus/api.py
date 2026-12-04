"""FastAPI boundary and startup wiring."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request
from fastapi.responses import HTMLResponse

from hephaestus.analytics import (
    department_summary,
    read_archive,
    read_departments,
    summary,
    tickets_frame,
)
from hephaestus.charts import dashboard_html
from hephaestus.desk import FixItDesk
from hephaestus.model import ReadOnlyTicketError, TicketNotFoundError
from hephaestus.schemas import (
    Department,
    StatsRead,
    TicketCreate,
    TicketRead,
    TicketStatus,
    TicketUpdate,
)
from hephaestus.storage import JsonReportStorage, load_config


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    config = load_config("config.json")
    app.state.departments = read_departments(config.departments_file)
    desk = FixItDesk(JsonReportStorage(config.reports_file))
    desk.load_archive(read_archive(config.archive_file))
    desk.load_reports()
    app.state.desk = desk
    yield


app = FastAPI(title="Project Hephaestus", lifespan=lifespan)


def get_desk(request: Request) -> FixItDesk:
    return request.app.state.desk


def get_departments(request: Request) -> pd.DataFrame:
    return request.app.state.departments


DeskDep = Annotated[FixItDesk, Depends(get_desk)]
DepartmentsDep = Annotated[pd.DataFrame, Depends(get_departments)]


@app.get("/tickets", response_model=list[TicketRead])
def list_tickets(
    desk: DeskDep,
    department: Annotated[Department | None, Query()] = None,
    status: Annotated[TicketStatus | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[TicketRead]:
    return [
        TicketRead.from_ticket(ticket)
        for ticket in desk.list_tickets(
            department=department, status=status, limit=limit
        )
    ]


@app.post("/tickets", response_model=TicketRead, status_code=201)
async def create_ticket(payload: TicketCreate, desk: DeskDep) -> TicketRead:
    return TicketRead.from_ticket(desk.report(payload.description, payload.department))


@app.patch("/tickets/{ticket_id}", response_model=TicketRead)
async def update_ticket(
    ticket_id: Annotated[int, Path(ge=1)],
    payload: TicketUpdate,
    desk: DeskDep,
) -> TicketRead:
    try:
        return TicketRead.from_ticket(desk.set_status(ticket_id, payload.status))
    except TicketNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ReadOnlyTicketError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@app.get("/stats", response_model=StatsRead)
def stats(desk: DeskDep, departments: DepartmentsDep) -> StatsRead:
    return StatsRead.model_validate(
        summary(tickets_frame(desk.records(), departments), departments)
    )


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(desk: DeskDep, departments: DepartmentsDep) -> HTMLResponse:
    frame = tickets_frame(desk.records(), departments)
    return HTMLResponse(dashboard_html(department_summary(frame, departments)))

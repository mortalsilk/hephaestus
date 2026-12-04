"""Validated request and response DTOs."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from hephaestus.model import Ticket

Department = Literal["trash", "streets", "lights_signs", "trees_parks", "nuisance"]
TicketStatus = Literal["Open", "Acknowledged", "Closed", "Archived"]
WebTicketStatus = Literal["Open", "Acknowledged", "Closed"]


class TicketCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    description: str = Field(min_length=3, max_length=1000)
    department: Department


class TicketUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: WebTicketStatus


class TicketRead(BaseModel):
    ticket_id: int
    description: str
    department: Department
    status: TicketStatus
    source: str
    created_at: datetime
    closed_at: datetime | None

    @classmethod
    def from_ticket(cls, ticket: Ticket) -> "TicketRead":
        return cls.model_validate(ticket.to_dict())


class DepartmentStats(BaseModel):
    department: Department
    display_name: str
    tickets: int
    closed_with_date: int
    median_days_to_close: float | None
    sla_days: float
    on_time_share: float | None
    seasonal_peer: Department | None
    seasonal_similarity: float | None


class StatsRead(BaseModel):
    total: int
    open: int
    web_reports: int
    missing_description_share: float
    by_department: list[DepartmentStats]

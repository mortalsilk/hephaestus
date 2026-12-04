"""Ticket operations, adapted from the lecture todo application."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from hephaestus.model import ReadOnlyTicketError, Ticket, TicketNotFoundError
from hephaestus.storage import ReportStorage


def utc_now() -> datetime:
    return datetime.now(UTC)


class FixItDesk:
    def __init__(
        self, storage: ReportStorage, clock: Callable[[], datetime] = utc_now
    ) -> None:
        self.storage = storage
        self.clock = clock
        self.tickets: dict[int, Ticket] = {}

    def load_archive(self, tickets: list[Ticket]) -> None:
        self.tickets.update({ticket.ticket_id: ticket for ticket in tickets})

    def load_reports(self) -> None:
        for record in self.storage.load():
            ticket = Ticket.from_dict(record)
            self.tickets[ticket.ticket_id] = ticket

    def _save_reports(self) -> None:
        self.storage.save(
            [
                ticket.to_dict()
                for ticket in self.tickets.values()
                if ticket.source == "web"
            ]
        )

    def report(self, description: str, department: str) -> Ticket:
        ticket = Ticket(
            max(self.tickets, default=0) + 1,
            description,
            department,
            "Open",
            self.clock(),
            source="web",
        )
        self.tickets[ticket.ticket_id] = ticket
        self._save_reports()
        return ticket

    def get(self, ticket_id: int) -> Ticket:
        if ticket_id not in self.tickets:
            raise TicketNotFoundError(ticket_id)
        return self.tickets[ticket_id]

    def list_tickets(
        self,
        *,
        department: str | None = None,
        status: str | None = None,
        limit: int = 20,
    ) -> list[Ticket]:
        tickets = [
            ticket
            for ticket in self.tickets.values()
            if (department is None or ticket.department == department)
            and (status is None or ticket.status == status)
        ]
        return sorted(
            tickets,
            key=lambda ticket: (ticket.created_at, ticket.ticket_id),
            reverse=True,
        )[:limit]

    def set_status(self, ticket_id: int, status: str) -> Ticket:
        ticket = self.get(ticket_id)
        if ticket.source != "web":
            raise ReadOnlyTicketError(ticket_id)
        if status not in ("Open", "Acknowledged", "Closed"):
            raise ValueError(f"Invalid web ticket status {status}")
        ticket.status = status
        if status == "Closed" and ticket.closed_at is None:
            ticket.closed_at = self.clock()
        elif status in ("Open", "Acknowledged"):
            ticket.closed_at = None
        self._save_reports()
        return ticket

    def records(self) -> list[dict[str, Any]]:
        return [ticket.to_dict() for ticket in self.tickets.values()]

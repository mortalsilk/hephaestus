"""Tickets and domain errors."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass
class Ticket:
    ticket_id: int
    description: str
    department: str
    status: str
    created_at: datetime
    closed_at: datetime | None = None
    source: str = "archive"

    @property
    def is_open(self) -> bool:
        return self.status in ("Open", "Acknowledged")

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible record."""
        return {
            "ticket_id": self.ticket_id,
            "description": self.description,
            "department": self.department,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Ticket":
        """Restore a serialized ticket."""
        return cls(
            ticket_id=data["ticket_id"],
            description=data["description"],
            department=data["department"],
            status=data["status"],
            created_at=datetime.fromisoformat(data["created_at"]),
            closed_at=datetime.fromisoformat(data["closed_at"])
            if data.get("closed_at")
            else None,
            source=data.get("source", "archive"),
        )


class TicketNotFoundError(Exception):
    def __init__(self, ticket_id: int) -> None:
        super().__init__(f"Ticket {ticket_id} was not found.")


class ReadOnlyTicketError(Exception):
    def __init__(self, ticket_id: int) -> None:
        super().__init__(f"Ticket {ticket_id} is a read-only archive ticket.")

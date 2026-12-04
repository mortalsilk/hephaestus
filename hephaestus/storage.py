"""Configuration and replaceable report storage."""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol


@dataclass(frozen=True)
class Config:
    archive_file: str
    departments_file: str
    reports_file: str


class ConfigError(Exception):
    """The configuration could not be loaded."""


def load_config(path: str | Path) -> Config:
    """Load all data paths from a JSON object."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ConfigError(f"{path} could not be read as JSON ({error})") from error
    if not isinstance(data, dict):
        raise ConfigError(f"{path} must contain a JSON object")
    for key in ("archive_file", "departments_file", "reports_file"):
        if key not in data:
            raise ConfigError(f"{path} is missing {key}")
        if not isinstance(data[key], str):
            raise ConfigError(f"{path} requires a string for {key}")
    return Config(data["archive_file"], data["departments_file"], data["reports_file"])


class ReportStorage(Protocol):
    def load(self) -> list[dict[str, Any]]: ...
    def save(self, records: list[dict[str, Any]]) -> None: ...


class JsonReportStorage:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self) -> list[dict[str, Any]]:
        """Recover from missing or corrupt report files."""
        try:
            records = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        except (ValueError, UnicodeError) as error:
            print(
                f"Warning: {self.path} contains invalid JSON ({error})", file=sys.stderr
            )
            return []
        if not isinstance(records, list):
            print(f"Warning: {self.path} must contain a JSON list", file=sys.stderr)
            return []
        return records

    def save(self, records: list[dict[str, Any]]) -> None:
        self.path.write_text(json.dumps(records, indent=2), encoding="utf-8")


class MemoryReportStorage:
    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []

    def load(self) -> list[dict[str, Any]]:
        return [record.copy() for record in self.records]

    def save(self, records: list[dict[str, Any]]) -> None:
        self.records = [record.copy() for record in records]

# End-Term Assignment: Project Hephaestus

*ELTE Python Course — Semester 2026/27/1 — End-Term Homework*

## Overview & Goal

Project Hephaestus is a compact web service for a city fix-it desk. Residents of Cambridge, Massachusetts report everyday neighbourhood problems (missed trash pickup, potholes, broken streetlights, overhanging branches, graffiti). Every report belongs to one of five city departments, each with a target closing time (SLA, in days).

You will build a FastAPI service with **five endpoints** that:

1. lists and filters tickets (`GET /tickets`), accepts new web reports (`POST /tickets`), and closes or reopens web reports (`PATCH /tickets/{ticket_id}`), saving web reports to a JSON file,
2. computes per-department SLA compliance with pandas and seasonal similarity across departments with NumPy (`GET /stats`),
3. serves one offline Plotly Express chart (`GET /dashboard`).

You receive two small read-only data files: `data/tickets.parquet` (6,000 tickets, January 2023 – October 2026) and `data/departments.csv` (5 rows).

The assignment covers **Lectures 1–9 only** (no regular expressions, no machine learning libraries). Every building block comes directly from the lecture `todo` package (Iterations 1–21) and Lecture 9's demos (`01_numpy_and_vectors.py`, `02_pandas3_workflow.py`, `03_plotly_charts.py`, `epoch_api.py`). You may reuse and adapt lecture code; disclose where in your README.

## Topic Coverage (Lectures 1–9)

| Lectures | Where it appears |
|:---|:---|
| 1 | `uv` project with `pyproject.toml` and `uv.lock`; AI-use disclosure in `README.md` |
| 2–4 | f-strings, branching, loops, string methods (`.strip`, `.lower`), lists, slicing, tuples `(peer, score)`, dicts, functions with defaults |
| 5 | `config.json`; JSON persistence (`reports.json`); missing/corrupt file recovery; comprehensions |
| 6–7 | `@dataclass` with `@property` and `@classmethod`; package layout; docstrings, type hints, `pyright`; `Protocol` & DI; custom exceptions; `pytest` fixtures, `parametrize`, `tmp_path`, fixture scopes; `Makefile` (`make ci`) |
| 8 | FastAPI (`GET`, `POST`, `PATCH`), Pydantic v2 DTOs, validated `Path`/`Query`, status codes 200 / 201 / 404 / 409 / 422, layered architecture, `Depends`, `lifespan`, `TestClient` + `dependency_overrides` |
| 9 | Injected clock `Callable[[], datetime]` + `set_status`; NumPy (`ndarray`, `axis=1`, `np.linalg.norm`, unit vectors, cosine similarity `unit @ unit.T`, `np.argsort`); pandas 3 (`read_parquet`, `read_csv`, `pd.to_datetime`, `.dt`, `assign`, `merge()`, `groupby().agg()`, missing-value policy); Plotly Express (sorted horizontal `px.bar`, computed title, offline `HTMLResponse`) |

---

## Domain Primer

### Ticket lifecycle

```text
Open  ->  Acknowledged  ->  Closed  ->  Archived
```

- `Open` and `Acknowledged` tickets are still open (`closed_at` is missing).
- `Closed` and `Archived` tickets are done (~99 % of the archive is `Archived`; ~2 % of archived tickets have no `closed_at`).
- `days_to_close = (closed_at - created_at)` in days, and `on_time = days_to_close <= sla_days`. Both are missing when `closed_at` is missing.

### Departments (`data/departments.csv`)

| Department | Display name | SLA (days) |
|:---|:---|---:|
| `trash` | Trash & Recycling | 2.0 |
| `streets` | Streets & Sidewalks | 5.0 |
| `nuisance` | Nuisance & Safety | 5.0 |
| `trees_parks` | Trees & Parks | 10.0 |
| `lights_signs` | Lights & Signs | 14.0 |

### Archive file (`data/tickets.parquet`)

6,000 read-only rows, UTC timestamps. Only the columns below are used by the service (`category`, `address`, and `url` are also in the file and may be ignored):

| Column | Type | Notes |
|:---|:---|:---|
| `ticket_id` | int | Unique (largest ID: `23144080`) |
| `description` | str | Resident text; **missing for 16.6 % of tickets** |
| `department` | str | One of the 5 departments above |
| `status` | str | `Open`, `Acknowledged`, `Closed`, or `Archived` |
| `created_at` | timestamp (UTC) | Always present |
| `closed_at` | timestamp (UTC) | Missing while open, and for ~2 % of archived tickets |

Source: City of Cambridge, *Commonwealth Connect Service Requests* (SeeClickFix), [data.cambridgema.gov](https://data.cambridgema.gov), dataset `2z9k-mv9g`. Credit it in your README.

### Sanity-check numbers (archive alone)

- 6,000 tickets: 64 open (1.1 %), 16.6 % missing description.
- Largest department: `trash` (2,170; 36 %); smallest: `trees_parks` (786; 13 %).
- Median closing days: `trash` 0.8, `streets` 3.0, `nuisance` 3.0, `trees_parks` 5.1, `lights_signs` 9.5.
- SLA on-time share: `trash` 80 % (`0.799`), `nuisance` 69 % (`0.692`), `streets` 68 % (`0.676`), `trees_parks` 60 % (`0.604`), `lights_signs` 58 % (`0.581`).
- Seasonal cosine similarity (12-month profiles): `trash` and `lights_signs` are most alike (`0.982`, steady year-round); `trees_parks` pairs with `nuisance` (`0.965`, summer peak); `streets` is the outlier (`0.698`, winter snow/ice spike).

---

## Detailed Requirements

### 1. Setup & Configuration

The starter kit (`hephaestus/`) provides `ASSIGNMENT.md`, `ASSIGNMENT.pdf`, `README.md`, `pyproject.toml`, `uv.lock`, `Makefile` (`lint`, `typecheck`, `test`, `ci`, `run`), `config.json`, `.gitignore`, `data/tickets.parquet`, and `data/departments.csv`. Run `uv sync` once; never `pip install`.

```json
{
  "archive_file": "data/tickets.parquet",
  "departments_file": "data/departments.csv",
  "reports_file": "data/reports.json"
}
```

- `load_config(path)` reads `config.json` into a frozen `Config` dataclass. No other file path may appear in application code.
- Missing file, invalid JSON, non-object JSON, or missing key raises `ConfigError` naming the file and problem.

### 2. Core Layer (plain Python)

The three core modules — `model.py`, `storage.py`, and `desk.py` — must **not** import `pandas`, `numpy`, `plotly`, `fastapi`, or `pydantic` (Lectures 8–9 layering rule; verified by a test).

#### `model.py`
- `@dataclass class Ticket`: `ticket_id: int`, `description: str`, `department: str`, `status: str`, `created_at: datetime`, `closed_at: datetime | None = None`, `source: str = "archive"`.
- `@property def is_open(self) -> bool`: `True` for `Open` and `Acknowledged`.
- `to_dict()` (ISO 8601 strings for datetimes) and `@classmethod from_dict(cls, data)` with `Ticket.from_dict(t.to_dict()) == t`.
- Custom exceptions: `TicketNotFoundError(ticket_id)` and `ReadOnlyTicketError(ticket_id)`.

#### `storage.py`
- `Config`, `ConfigError`, `load_config(path)`.
- `ReportStorage(Protocol)` with `load() -> list[dict[str, Any]]` and `save(records: list[dict[str, Any]]) -> None`.
- `JsonReportStorage(path)`: reads/writes a UTF-8 JSON list. Missing file returns `[]`; invalid JSON or non-list prints a warning to `sys.stderr` and returns `[]` without crashing.
- `MemoryReportStorage`: stores copies in memory for tests.

#### `desk.py`
`FixItDesk(storage: ReportStorage, clock: Callable[[], datetime] = utc_now)` holds all tickets in `dict[int, Ticket]`:
- `load_archive(tickets)` and `load_reports()`.
- `report(description, department) -> Ticket`: creates an `Open` ticket with `ticket_id = max(self.tickets, default=0) + 1`, `created_at = self.clock()`, `source = "web"`, and persists **web tickets only** through `storage`.
- `get(ticket_id) -> Ticket`: raises `TicketNotFoundError` if absent.
- `list_tickets(*, department=None, status=None, limit=20) -> list[Ticket]`: filters by exact `department` and `status`, sorts newest first by `(created_at, ticket_id)`, returns up to `limit`.
- `set_status(ticket_id, status) -> Ticket` (Lecture 9 Iteration 19b): raises `TicketNotFoundError` if missing and `ReadOnlyTicketError` if `source != "web"`; moving to `Closed` stamps `closed_at = self.clock()` when `closed_at is None`; moving to `Open` or `Acknowledged` clears `closed_at = None`; saves web reports.
- `records() -> list[dict[str, Any]]`: `[t.to_dict() for t in self.tickets.values()]`.

### 3. Analytics & NumPy (`analytics.py`)

Adapter module (may import `pandas` and `numpy`; no `iterrows()`, no chained assignment):

- **`read_archive(path) -> list[Ticket]`**: reads Parquet (`description=""` when missing; `closed_at=None` when missing; `source="archive"`).
- **`read_departments(path) -> pd.DataFrame`**: reads `departments.csv`.
- **`tickets_frame(records, departments) -> pd.DataFrame`**: parses `created_at` and `closed_at` once with `pd.to_datetime(..., utc=True, format="ISO8601")`, attaches `display_name` and `sla_days` via `merge(departments, on="department", how="left", validate="many_to_one")`, and derives `is_open`, `days_to_close`, and `on_time = (days <= sla_days).where(days.notna())`.
- **`seasonal_peers(frame) -> dict[str, tuple[str, float]]`** (NumPy cosine similarity, Lecture 9 Section 2):
  1. Count tickets per `(department, month)` into a DataFrame (`unstack(fill_value=0)`). If fewer than 2 departments appear, return `{}`.
  2. Convert to a `float32` NumPy matrix, normalize every row to length 1 with `np.linalg.norm(matrix, axis=1, keepdims=True)` and `np.maximum(lengths, 1e-12)`, and compute pairwise cosines via `scores = unit @ unit.T`.
  3. For each row, rank with `np.argsort(scores[row])[::-1]` and pick the highest-scoring **other** department with `score > 0`, rounded to 3 decimals.
- **`department_summary(frame, departments) -> pd.DataFrame`**: `groupby("department").agg(...)` for `tickets`, `closed_with_date`, `median_days_to_close`, `on_time_share`, merged back onto `departments` (`how="left", validate="one_to_one"`) so departments with 0 tickets still appear, sorted by `tickets` descending.
- **`summary(frame, departments) -> dict[str, Any]`**: builds the `GET /stats` dictionary (`total`, `open`, `web_reports`, `missing_description_share`, `by_department`).

**Missing-value policy** (also document in your README):

| Column | Missing means | Policy |
|:---|:---|:---|
| `description` | Resident typed nothing | Kept in all counts; measured in `missing_description_share` |
| `closed_at` | Still open, or archived without a closing date | Left out of `median_days_to_close` and `on_time_share`; never filled with 0 or today |

### 4. Dashboard (`charts.py`)

Adapter module (may import `plotly`):

- **`sla_figure(dept_stats) -> Figure`**: drops rows without `on_time_share`, sorts ascending, and builds a horizontal `px.bar(..., orientation="h")` with:
  - x-axis range `[0, 1]` and `tickformat=".0%"`,
  - plain-word axis labels (`labels={...}`),
  - `hover_data` showing `sla_days`, `median_days_to_close`, and `closed_with_date`,
  - a **computed point title** naming the highest and lowest departments (e.g. `"Trash & Recycling meets its target 80% of the time; Lights & Signs 58%"`).
- **`dashboard_html(dept_stats) -> str`**: returns `sla_figure(dept_stats).to_html(include_plotlyjs=True)` so the page works offline.

### 5. Web API (`schemas.py`, `api.py`, `main.py`)

| Method | Path | Success | Errors |
|:---|:---|:---|:---|
| `GET` | `/tickets` | `200` + `list[TicketRead]` (`department`, `status`, `limit` 1–100) | `422` invalid query |
| `POST` | `/tickets` | `201` + `TicketRead` | `422` invalid body |
| `PATCH` | `/tickets/{ticket_id}` | `200` + `TicketRead` | `404` unknown ID; `409` read-only archive; `422` invalid ID/body |
| `GET` | `/stats` | `200` + `StatsRead` | — |
| `GET` | `/dashboard` | `200` + offline HTML | — |

FastAPI provides `/docs` automatically.

#### DTOs (`schemas.py`)

```python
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
    def from_ticket(cls, ticket: Ticket) -> "TicketRead": ...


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
```

#### Wiring (`api.py`, `main.py`)
- Two providers (`get_desk`, `get_departments`) with `Annotated[..., Depends(...)]` aliases.
- `@asynccontextmanager` `lifespan` loads `departments.csv`, the Parquet archive, and saved web reports once (no `@app.on_event`).
- Routes stay thin and translate `TicketNotFoundError` → `404` and `ReadOnlyTicketError` → `409`.
- `main.py` exposes `from hephaestus.api import app`.

### 6. Tests (`tests/`)

At least these 10 tests, all offline, using `dependency_overrides` (never writing `data/reports.json`), `FakeClock`, and `tmp_path`:

| # | What it checks |
|:---|:---|
| 1 | `Ticket` `to_dict` / `from_dict` round trip (with and without `closed_at`) and `is_open` across all four statuses (`parametrize`) |
| 2 | `report()` uses the clock and next free ID; `set_status()` stamps/clears `closed_at` and rejects archive tickets (`ReadOnlyTicketError`) |
| 3 | `list_tickets()` filters and sorts newest first |
| 4 | `JsonReportStorage` persists web reports (not archive tickets) across a restart and handles missing/corrupt files without crashing (`tmp_path`) |
| 5 | `load_config` raises `ConfigError` for missing file, invalid JSON, non-object JSON, and missing key (`parametrize`) |
| 6 | Core modules (`model.py`, `storage.py`, `desk.py`) do not import `pandas`, `numpy`, `plotly`, `fastapi`, or `pydantic` |
| 7 | `summary()` merges `sla_days`, computes exact `on_time_share`, and leaves open tickets out of closing times |
| 8 | `seasonal_peers()` pairs departments with matching monthly vectors (`1.0`) and omits orthogonal ones (`0.0`) |
| 9 | `POST /tickets` (`201`), `GET /tickets` filters, `PATCH /tickets/{id}` closing/reopening (`200`), archive edit (`409`), unknown ID (`404`), bad body/params (`422`) |
| 10 | `GET /stats` counts new web reports; `GET /dashboard` returns `text/html` containing the Plotly chart and embedded `plotly.js` |

### 7. README

Replace the starter `README.md` with your own containing: (1) Setup & run (`uv sync`, `make run`, `make ci`); (2) `curl` examples for all five endpoints; (3) Core vs. adapter table; (4) Missing-value policy table; (5) 3–4 bullet findings from `/stats` and `/dashboard`; (6) Data credit; (7) AI-use disclosure (Lecture 1 policy).

---

## Example Usage Scenario

Responses measured on the reference solution (timestamps will differ):

1. **Start:** `make run`.
2. **Submit a report (`201`):**
   ```bash
   curl -X POST http://127.0.0.1:8000/tickets -H "Content-Type: application/json" \
        -d '{"description": "The streetlight in front of 175 Brattle St has been out for a week", "department": "lights_signs"}'
   # {"ticket_id":23144081,"description":"...","department":"lights_signs","status":"Open","source":"web","created_at":"...","closed_at":null}
   ```
3. **List newest (`200`):** `GET /tickets?department=lights_signs&limit=2` returns `23144081` first, then `23143615`.
4. **Close (`200`):** `PATCH /tickets/23144081` with `{"status": "Closed"}` stamps `closed_at` and updates `data/reports.json`.
5. **Errors:** `PATCH /tickets/23107060` returns `409`; `PATCH /tickets/1` returns `404`; `POST /tickets` with `{"description": "", "department": "lights_signs", "priority": "high"}` returns `422`.
6. **Stats (`200`):** `GET /stats` returns `total: 6001`, `open: 64`, `web_reports: 1`, `missing_description_share: 0.165`, and all five `by_department` entries with `on_time_share` and `seasonal_peer` (e.g. `trees_parks` → `nuisance`, `0.965`; `streets` → `trash`, `0.698`).
7. **Dashboard (`200`):** Open `http://127.0.0.1:8000/dashboard` — offline HTML (~4.8 MB) titled `"Trash & Recycling meets its target 80% of the time; Lights & Signs 58%"`.
8. **Restart:** Stop and restart the server; `GET /tickets?limit=1` still returns closed ticket `23144081`.

---

## Recommended Layout

```text
hephaestus/
├── ASSIGNMENT.md / ASSIGNMENT.pdf   # provided
├── config.json / Makefile           # provided
├── pyproject.toml / uv.lock         # provided
├── .gitignore                       # provided
├── README.md                        # yours (Section 7)
├── main.py                          # from hephaestus.api import app
├── data/
│   ├── tickets.parquet              # provided, read-only
│   ├── departments.csv              # provided, read-only
│   └── reports.json                 # written by the service
├── hephaestus/
│   ├── __init__.py
│   ├── model.py                     # core: Ticket, exceptions
│   ├── storage.py                   # core: Config, load_config, ReportStorage
│   ├── desk.py                      # core: FixItDesk
│   ├── analytics.py                 # pandas + NumPy: archive, merge, seasonal_peers, summary
│   ├── charts.py                    # Plotly: sla_figure, dashboard_html
│   ├── schemas.py                   # Pydantic DTOs
│   └── api.py                       # FastAPI: 2 providers, lifespan, 5 routes
└── tests/
    ├── __init__.py
    ├── conftest.py                  # FakeClock, fixtures, TestClient with overrides
    ├── test_core.py
    ├── test_analytics.py
    └── test_api.py
```

## Scoring System (100 Points Total)

| Category | Task Description | Points |
|:---------|:-----------------|-------:|
| **Setup & Configuration (5)** | `config.json` drives all paths; `ConfigError`; `make ci` and `make run` work after `uv sync` | 5 |
| **Domain & Persistence (20)** | `Ticket` dataclass (`is_open`, `to_dict`/`from_dict`); `FixItDesk` (clock, next free ID, `list_tickets`, `set_status`) | 12 |
| | `ReportStorage` Protocol + `JsonReportStorage` survives restart & broken files; layering rule holds | 8 |
| **Analytics & NumPy (25)** | `read_archive` & `read_departments` handle missing values cleanly | 4 |
| | `tickets_frame` (`merge`), `department_summary` (`groupby().agg()`), and `summary` are vectorised and apply the missing-value policy | 13 |
| | `seasonal_peers` uses NumPy unit vectors (`linalg.norm`), `unit @ unit.T`, and `np.argsort` | 8 |
| **Dashboard (10)** | Sorted horizontal `px.bar` (aggregated upstream, computed point title, `%` axis, `hover_data`) as offline HTML | 10 |
| **Web API (20)** | Five endpoints with DTOs, validated `Path`/`Query`, and exact status codes | 12 |
| | Two providers with `Depends`, and `lifespan` | 4 |
| | `404` and `409` translated from domain errors at the boundary | 4 |
| **Tests & Quality (20)** | The 10 required tests | 12 |
| | Offline, using `dependency_overrides`, `FakeClock`, and `tmp_path` | 5 |
| | `make ci` is clean (`ruff`, `pyright`, `pytest`) | 3 |

## Submission Checklist

Submit the project folder including `data/tickets.parquet`, `data/departments.csv`, `pyproject.toml`, `uv.lock`, and your `README.md`. Exclude `.venv/`, `data/reports.json`, and caches (`.gitignore`). Verify `uv sync`, `make ci`, `make run`, and persistence across a restart before submitting.

---

*Good luck, and may your potholes be few.*

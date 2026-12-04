# Hephaestus

A compact FastAPI service for a city fix-it desk, built as an ELTE third-semester Python practice project.

Residents can submit neighbourhood problems, browse tickets, and close or reopen web reports. Historical Cambridge service requests provide the archive data. The service uses pandas for department SLA statistics, NumPy for seasonal similarity, and Plotly for an offline dashboard. Web reports persist in a JSON file.

## Run locally

Requires Python 3.12+ and uv.

```bash
uv sync
make run
```

Open [API docs](http://127.0.0.1:8000/docs) or the [dashboard](http://127.0.0.1:8000/dashboard).

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/tickets` | Browse and filter tickets |
| POST | `/tickets` | Submit a web report |
| PATCH | `/tickets/{ticket_id}` | Update a web report's status |
| GET | `/stats` | View department statistics and seasonal peers |
| GET | `/dashboard` | View the offline SLA chart |

Run `make ci` for linting, type checking, and tests. Data paths are configured in `config.json`.

Missing descriptions stay in ticket counts. Tickets without closing dates are excluded from closing-time and SLA measurements.

Data comes from the City of Cambridge's Commonwealth Connect Service Requests (SeeClickFix), dataset [2z9k-mv9g](https://data.cambridgema.gov/).

The implementation adapts the course's todo application and Lecture 9 analytics examples. OpenAI Codex assisted with implementation and testing.

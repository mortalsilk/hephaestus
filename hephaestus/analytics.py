"""Pandas summaries and NumPy seasonal profiles from Lecture 9."""

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from hephaestus.model import Ticket


def read_archive(path: str | Path) -> list[Ticket]:
    frame = pd.read_parquet(path)
    frame = frame.assign(description=frame["description"].fillna(""))
    tickets = []
    for record in frame.to_dict("records"):
        tickets.append(
            Ticket(
                ticket_id=int(record["ticket_id"]),
                description=record["description"],
                department=record["department"],
                status=record["status"],
                created_at=record["created_at"].to_pydatetime(),
                closed_at=None
                if pd.isna(record["closed_at"])
                else record["closed_at"].to_pydatetime(),
            )
        )
    return tickets


def read_departments(path: str | Path) -> pd.DataFrame:
    return pd.read_csv(path)


def tickets_frame(
    records: list[dict[str, Any]],
    departments: pd.DataFrame,
) -> pd.DataFrame:
    frame = pd.DataFrame(
        records,
        columns=[
            "ticket_id",
            "description",
            "department",
            "status",
            "created_at",
            "closed_at",
            "source",
        ],
    )
    frame = frame.assign(
        created_at=pd.to_datetime(frame["created_at"], utc=True, format="ISO8601"),
        closed_at=pd.to_datetime(frame["closed_at"], utc=True, format="ISO8601"),
    ).merge(departments, on="department", how="left", validate="many_to_one")
    days = (frame["closed_at"] - frame["created_at"]).dt.total_seconds() / 86400
    return frame.assign(
        is_open=frame["status"].isin(["Open", "Acknowledged"]),
        days_to_close=days,
        on_time=(days <= frame["sla_days"]).where(days.notna()),
    )


def seasonal_peers(frame: pd.DataFrame) -> dict[str, tuple[str, float]]:
    counts = (
        frame.assign(month=frame["created_at"].dt.month)
        .groupby(["department", "month"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=range(1, 13), fill_value=0)
    )
    if len(counts) < 2:
        return {}
    matrix = counts.to_numpy(dtype=np.float32)
    lengths = np.linalg.norm(matrix, axis=1, keepdims=True)
    unit = matrix / np.maximum(lengths, 1e-12)
    scores = unit @ unit.T
    peers = {}
    for row, department in enumerate(counts.index):
        for other in np.argsort(scores[row])[::-1]:
            if other != row and scores[row, other] > 0:
                peers[department] = (
                    str(counts.index[other]),
                    round(float(scores[row, other]), 3),
                )
                break
    return peers


def department_summary(
    frame: pd.DataFrame,
    departments: pd.DataFrame,
) -> pd.DataFrame:
    grouped = frame.groupby("department").agg(
        tickets=("ticket_id", "size"),
        closed_with_date=("closed_at", "count"),
        median_days_to_close=("days_to_close", "median"),
        on_time_share=("on_time", "mean"),
    )
    result = departments.merge(
        grouped, on="department", how="left", validate="one_to_one"
    )
    result = result.assign(
        tickets=result["tickets"].fillna(0).astype(int),
        closed_with_date=result["closed_with_date"].fillna(0).astype(int),
    )
    return result.sort_values("tickets", ascending=False)


def summary(frame: pd.DataFrame, departments: pd.DataFrame) -> dict[str, Any]:
    peers = seasonal_peers(frame)
    rows = department_summary(frame, departments).to_dict("records")
    for row in rows:
        for column in ("median_days_to_close", "on_time_share"):
            row[column] = None if pd.isna(row[column]) else float(row[column])
        peer, score = peers.get(row["department"], (None, None))
        row["seasonal_peer"] = peer
        row["seasonal_similarity"] = score
    return {
        "total": len(frame),
        "open": int(frame["is_open"].sum()),
        "web_reports": int(frame["source"].eq("web").sum()),
        "missing_description_share": float(
            frame["description"].fillna("").str.strip().eq("").mean()
        )
        if len(frame)
        else 0.0,
        "by_department": rows,
    }

"""An offline SLA chart using Lecture 9's Plotly Express pattern."""

import pandas as pd
import plotly.express as px
from plotly.graph_objects import Figure


def sla_figure(dept_stats: pd.DataFrame) -> Figure:
    rows = dept_stats.dropna(subset=["on_time_share"]).sort_values("on_time_share")
    title = "No closing dates are available"
    if len(rows):
        low, high = rows.iloc[0], rows.iloc[-1]
        title = (
            f"{high['display_name']} meets its target "
            f"{high['on_time_share']:.0%} of the time; "
            f"{low['display_name']} {low['on_time_share']:.0%}"
        )
    figure = px.bar(
        rows,
        x="on_time_share",
        y="display_name",
        orientation="h",
        title=title,
        labels={
            "on_time_share": "Closed within target",
            "display_name": "Department",
            "sla_days": "Target days",
            "median_days_to_close": "Median closing days",
            "closed_with_date": "Tickets with closing dates",
        },
        hover_data=["sla_days", "median_days_to_close", "closed_with_date"],
    )
    figure.update_xaxes(range=[0, 1], tickformat=".0%")
    return figure


def dashboard_html(dept_stats: pd.DataFrame) -> str:
    return sla_figure(dept_stats).to_html(include_plotlyjs=True)

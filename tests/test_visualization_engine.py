"""Tests for the deterministic backend visualization decision engine."""

from __future__ import annotations

import math

import pandas as pd

from backend.services.visualization_engine import decide_visualization


def test_single_number_returns_kpi():
    df = pd.DataFrame({"total_revenue": [45210.5]})
    spec = decide_visualization(df, "Quel est le chiffre d'affaires total ?")

    assert spec["type"] == "kpi"
    assert len(spec["kpis"]) == 1
    assert spec["kpis"][0]["value"] == 45210.5


def test_temporal_returns_line_sorted_chronologically():
    df = pd.DataFrame(
        {
            "month": ["2025-03", "2025-01", "2025-02"],
            "sales": [300, 100, 200],
        }
    )
    spec = decide_visualization(df, "Comment ont évolué les ventes par mois ?")

    assert spec["type"] == "line"
    assert spec["x_column"] == "month"
    assert spec["y_columns"] == ["sales"]
    assert [r["month"] for r in spec["data"]] == ["2025-01", "2025-02", "2025-03"]


def test_categorical_bar_grouped_bar_donut_and_scatter():
    df_bar = pd.DataFrame({"category": ["Audio", "PC"], "sales": [500, 900]})
    assert decide_visualization(df_bar, "Compare les ventes par catégorie")["type"] == "bar"

    df_donut = pd.DataFrame({"region": ["Nord", "Sud", "Est"], "sales": [40, 35, 25]})
    assert (
        decide_visualization(df_donut, "Quelle est la répartition des ventes par région ?")[
            "type"
        ]
        == "donut"
    )

    df_grouped = pd.DataFrame(
        {"category": ["A", "B"], "revenue": [100, 200], "cost": [40, 90]}
    )
    assert (
        decide_visualization(df_grouped, "Compare chiffre d'affaires et coût")[
            "type"
        ]
        == "grouped_bar"
    )

    df_scatter = pd.DataFrame({"price": [10, 20, 30], "quantity": [100, 60, 25]})
    assert decide_visualization(df_scatter, "Relation prix quantité")["type"] == "scatter"


def test_semantic_intent_and_empty_or_invalid_data_never_invent_charts():
    df = pd.DataFrame({"category": ["A", "B"], "sales": [10, 20]})
    assert decide_visualization(df, "Avis clients", intent="semantic")["type"] == "none"

    df_empty = pd.DataFrame()
    assert decide_visualization(df_empty, "Total")["type"] == "none"

    df_nan = pd.DataFrame({"label": ["A", "B"], "val": [math.nan, math.inf]})
    assert decide_visualization(df_nan, "Valeurs")["type"] == "table"

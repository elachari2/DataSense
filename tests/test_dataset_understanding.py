"""Tests for automatic Dataset Understanding, ambiguity detection, and confirmation."""

from __future__ import annotations

import pandas as pd

from backend.services.dataset_understanding import (
    build_dataset_profile,
    build_llm_context,
    convert_temporal_columns,
    sanitize_user_text,
    suggest_questions,
)


def test_build_profile_infers_roles_meanings_domain_and_quality():
    df = pd.DataFrame(
        {
            "order_id": ["O1", "O2", "O3", "O4"],
            "order_date": ["2025-01-10", "2025-02-15", "2025-03-20", "2025-04-25"],
            "product_name": ["Casque", "Clavier", "Casque", "Souris"],
            "category": ["Audio", "Périphériques", "Audio", "Périphériques"],
            "revenue": [120.0, 80.0, 120.0, -10.0],
            "customer_review": [
                "Très bon son, livraison rapide et soignée.",
                "Clavier bruyant et touche entrée bloquée à la réception.",
                "Excellent produit conforme à la description.",
                "Déçu par la batterie qui se vide trop vite.",
            ],
        }
    )

    profile = build_dataset_profile(df, "Ventes Audio 2025")

    assert profile["domain"]["key"] == "sales"
    assert profile["row_count"] == 4
    assert profile["column_count"] == 6

    by_name = {col["name"]: col for col in profile["columns"]}
    assert by_name["order_id"]["role"] == "identifier"
    assert by_name["order_date"]["role"] == "temporal"
    assert by_name["revenue"]["role"] == "numeric"
    assert by_name["revenue"]["meaning"] == "revenue"
    assert by_name["customer_review"]["role"] == "text"
    assert by_name["customer_review"]["meaning"] == "review_text"

    # Negative revenue detected as anomaly
    assert any(a["kind"] == "negative_amount" for a in profile["anomalies"])
    # Suggested questions must be grounded in actual columns
    questions_text = " ".join(profile["suggested_questions"])
    assert "Chiffre d'affaires" in questions_text
    assert any("insatisfaction" in q.lower() for q in profile["suggested_questions"])


def test_detects_multiple_money_ambiguities_and_generic_amount():
    df = pd.DataFrame(
        {
            "invoice_id": [1, 2, 3],
            "amount": [100.0, 200.0, 300.0],
            "payment": [100.0, 180.0, 300.0],
            "cost": [60.0, 110.0, 170.0],
        }
    )

    profile = build_dataset_profile(df, "Factures")
    ambiguity_ids = {a["id"] for a in profile["ambiguities"]}

    assert "meaning:amount" in ambiguity_ids
    assert "primary_measure" in ambiguity_ids

    # Applying user confirmation resolves ambiguity and persists in context
    confirmed_profile = build_dataset_profile(
        df,
        "Factures",
        confirmations={
            "amount": {"meaning": "revenue", "description": "Montant HT facturé au client"}
        },
    )
    by_name = {col["name"]: col for col in confirmed_profile["columns"]}
    assert by_name["amount"]["confirmed"] is True
    assert by_name["amount"]["meaning"] == "revenue"
    assert by_name["amount"]["confidence"] == 1.0

    ctx_local = build_llm_context(confirmed_profile, include_values=True)
    ctx_cloud = build_llm_context(confirmed_profile, include_values=False)
    assert "confirmed by user" in ctx_local
    assert "Montant HT facturé au client" in ctx_cloud


def test_convert_temporal_columns_and_sanitize_text():
    df = pd.DataFrame(
        {
            "created_at": ["2024-05-01", "2025-06-15"],
            "label": ["A", "B"],
        }
    )
    converted_df, converted_cols = convert_temporal_columns(df)
    assert converted_cols == ["created_at"]
    assert pd.api.types.is_datetime64_any_dtype(converted_df["created_at"])

    assert sanitize_user_text("Hello\n\x00world\t!") == "Hello world !"
    empty_suggest = suggest_questions(
        build_dataset_profile(pd.DataFrame({"x": [1, 2]}), "Mini")
    )
    assert len(empty_suggest) >= 1


def test_real_world_dates_list_columns_suggestions_and_quoting():
    df = pd.DataFrame(
        {
            "Order Date": ["11/8/2017", "12/15/2018", "3/4/2019"],
            "date_added": ["September 9, 2019", "October 12, 2020", "January 1, 2021"],
            "Sales": [120.5, 240.0, 99.9],
            "cast": [
                "Actor One, Actor Two, Actor Three, Actor Four, Actor Five, Actor Six",
                "Actor A, Actor B, Actor C, Actor D, Actor E, Actor F",
                "Actor X, Actor Y, Actor Z, Actor W, Actor Q, Actor R",
            ],
            "description": [
                "In a dystopian future, an engineer uncovers a secret robot conspiracy.",
                "A police detective investigates mysterious crimes across Paris.",
                "Two young friends discover an ancient map hidden beneath the city.",
            ],
        }
    )

    converted_df, converted_cols = convert_temporal_columns(df)
    assert "Order Date" in converted_cols
    assert "date_added" in converted_cols
    assert pd.api.types.is_datetime64_any_dtype(converted_df["Order Date"])
    assert pd.api.types.is_datetime64_any_dtype(converted_df["date_added"])

    profile = build_dataset_profile(df, "Catalogue")
    by_name = {c["name"]: c for c in profile["columns"]}
    assert by_name["cast"]["role"] == "categorical"
    assert by_name["description"]["role"] == "text"
    assert by_name["description"]["meaning"] == "document_text"

    questions = profile["suggested_questions"]
    assert not any("insatisfaction" in q.lower() for q in questions)
    assert any("thème précis" in q.lower() for q in questions)

    ctx = build_llm_context(profile, include_values=False)
    assert '"Order Date"' in ctx
    assert '"Sales"' in ctx
    assert 'EXTRACT(YEAR FROM "Order Date")' in ctx

"""Backend visualization decision and data-integrity validation engine.

Charts are decided deterministically from the actual query result DataFrame and
analytical intent — never blindly from an LLM suggestion.
"""

from __future__ import annotations

import math
import re
from typing import Any, Optional

import pandas as pd

from backend.services.dataset_understanding import friendly_label

_TEMPORAL_NAME_RE = re.compile(
    r"(date|day|jour|month|mois|year|annee|année|quarter|trimestre|week|semaine|period|periode|période|time)",
    re.IGNORECASE,
)
_ISO_PREFIX_RE = re.compile(r"^\d{4}(?:[-/]\d{1,2}(?:[-/]\d{1,2})?)?$")
_SHARE_QUESTION_RE = re.compile(
    r"\b(part|parts|share|repartition|répartition|distribution|proportion|pourcentage|percentage|ratio|breakdown)\b",
    re.IGNORECASE,
)
_ID_NAME_RE = re.compile(r"(^id$|_id$|^uuid$)", re.IGNORECASE)

MAX_CHART_ROWS = 50


def _json_safe(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return int(value)
    if isinstance(value, float):
        return round(value, 6) if math.isfinite(value) else None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    try:
        num = float(value)
        return round(num, 6) if math.isfinite(num) else None
    except (TypeError, ValueError):
        return str(value)


def _column_label(col_name: str, profile: Optional[dict[str, Any]] = None) -> str:
    if profile:
        for col in profile.get("columns", []):
            if col.get("name") == col_name and col.get("label"):
                return str(col["label"])
    return friendly_label(col_name)


def _is_temporal_series(series: pd.Series, col_name: str) -> bool:
    if pd.api.types.is_datetime64_any_dtype(series):
        return True
    non_null = series.dropna()
    if non_null.empty:
        return False
    if _TEMPORAL_NAME_RE.search(col_name):
        if pd.api.types.is_integer_dtype(series):
            nums = pd.to_numeric(non_null, errors="coerce").dropna()
            if not nums.empty and ((nums >= 1900) & (nums <= 2100)).all():
                return True
        if non_null.astype(str).map(lambda s: bool(_ISO_PREFIX_RE.match(s.strip()))).mean() >= 0.8:
            return True
    if non_null.astype(str).map(lambda s: bool(_ISO_PREFIX_RE.match(s.strip()))).mean() >= 0.9:
        return True
    return False


def _is_valid_numeric(series: pd.Series) -> bool:
    if pd.api.types.is_bool_dtype(series):
        return False
    if pd.api.types.is_numeric_dtype(series):
        vals = pd.to_numeric(series, errors="coerce").dropna()
        return not vals.empty and bool(vals.map(lambda v: math.isfinite(float(v))).any())
    return False


def _sanitize_chart_rows(
    df: pd.DataFrame,
    columns: list[str],
    limit: int = MAX_CHART_ROWS,
) -> list[dict[str, Any]]:
    subset = df[columns].head(limit).copy()
    records: list[dict[str, Any]] = []
    for rec in subset.to_dict(orient="records"):
        clean = {str(k): _json_safe(v) for k, v in rec.items()}
        records.append(clean)
    return records


def _none_spec(reason: str) -> dict[str, Any]:
    return {
        "type": "none",
        "title": None,
        "description": reason,
        "x_column": None,
        "y_columns": [],
        "kpis": [],
        "data": [],
        "data_columns": [],
        "column_labels": {},
    }


def decide_visualization(
    df: Optional[pd.DataFrame],
    question: str,
    *,
    intent: str = "structured",
    profile: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Select and validate the most appropriate visualization from real results."""
    if intent in {"semantic", "clarification_required", "data_quality", "exploration"}:
        return _none_spec("Aucune visualisation graphique requise pour ce type de réponse.")

    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return _none_spec("Aucune donnée disponible pour construire une visualisation.")

    all_cols = [str(c) for c in df.columns]
    if not all_cols:
        return _none_spec("Aucune colonne exploitable dans les résultats.")

    numeric_cols = [
        col
        for col in all_cols
        if _is_valid_numeric(df[col]) and not _ID_NAME_RE.match(col)
    ]
    if not numeric_cols:
        # Fallback if the sole numeric column is an explicit count/id expression.
        numeric_cols = [col for col in all_cols if _is_valid_numeric(df[col])]

    temporal_cols = [
        col
        for col in all_cols
        if col not in numeric_cols and _is_temporal_series(df[col], col)
    ]
    # Also treat numeric year/month columns as temporal axes when another numeric measure exists.
    if not temporal_cols and len(numeric_cols) >= 2:
        for col in list(numeric_cols):
            if _is_temporal_series(df[col], col):
                temporal_cols.append(col)
                numeric_cols.remove(col)
                break

    categorical_cols = [
        col
        for col in all_cols
        if col not in numeric_cols
        and col not in temporal_cols
        and 1 <= int(df[col].nunique(dropna=True)) <= 25
    ]

    labels = {col: _column_label(col, profile) for col in all_cols}

    # 1. Single-row numerical result -> KPI card(s)
    if len(df) == 1 and 1 <= len(numeric_cols) <= 3:
        kpis = []
        row = df.iloc[0]
        for col in numeric_cols:
            val = _json_safe(row[col])
            if val is not None:
                kpis.append({"column": col, "label": labels[col], "value": val})
        if kpis:
            return {
                "type": "kpi",
                "title": kpis[0]["label"] if len(kpis) == 1 else "Indicateurs clés",
                "description": "Valeur calculée directement à partir de vos données.",
                "x_column": None,
                "y_columns": [k["column"] for k in kpis],
                "kpis": kpis,
                "data": _sanitize_chart_rows(df, all_cols, limit=1),
                "data_columns": all_cols,
                "column_labels": labels,
            }

    # 2. Time series -> Line chart
    if temporal_cols and numeric_cols and len(df) >= 2:
        x_col = temporal_cols[0]
        y_cols = numeric_cols[:3]
        ordered = df.dropna(subset=[x_col]).sort_values(by=x_col, ascending=True)
        valid_rows = ordered.dropna(subset=y_cols, how="all")
        if len(valid_rows) >= 2:
            data = _sanitize_chart_rows(valid_rows, [x_col, *y_cols])
            return {
                "type": "line",
                "title": f"Évolution de « {labels[y_cols[0]]} » par « {labels[x_col]} »",
                "description": "Série temporelle basée sur les enregistrements disponibles.",
                "x_column": x_col,
                "y_columns": y_cols,
                "kpis": [],
                "data": data,
                "data_columns": [x_col, *y_cols],
                "column_labels": labels,
            }

    # 3. Multiple metrics across categories -> Grouped bar chart
    if categorical_cols and len(numeric_cols) >= 2 and 2 <= len(df) <= 15:
        x_col = categorical_cols[0]
        y_cols = numeric_cols[:3]
        valid_rows = df.dropna(subset=[x_col]).dropna(subset=y_cols, how="all")
        if len(valid_rows) >= 2:
            return {
                "type": "grouped_bar",
                "title": f"Comparaison par « {labels[x_col]} »",
                "description": "Comparaison de plusieurs indicateurs vérifiés.",
                "x_column": x_col,
                "y_columns": y_cols,
                "kpis": [],
                "data": _sanitize_chart_rows(valid_rows, [x_col, *y_cols]),
                "data_columns": [x_col, *y_cols],
                "column_labels": labels,
            }

    # 4. Small positive distribution -> Donut chart
    if categorical_cols and len(numeric_cols) == 1 and 2 <= len(df) <= 6:
        x_col = categorical_cols[0]
        y_col = numeric_cols[0]
        y_vals = pd.to_numeric(df[y_col], errors="coerce").dropna()
        if (
            _SHARE_QUESTION_RE.search(question or "")
            and len(y_vals) == len(df)
            and bool((y_vals > 0).all())
        ):
            return {
                "type": "donut",
                "title": f"Répartition de « {labels[y_col]} » par « {labels[x_col]} »",
                "description": "Part relative calculée sur des valeurs positives.",
                "x_column": x_col,
                "y_columns": [y_col],
                "kpis": [],
                "data": _sanitize_chart_rows(df, [x_col, y_col]),
                "data_columns": [x_col, y_col],
                "column_labels": labels,
            }

    # 5. Categories + single numeric measure -> Bar chart
    if categorical_cols and numeric_cols and len(df) >= 2:
        x_col = categorical_cols[0]
        y_col = numeric_cols[0]
        valid_rows = df.dropna(subset=[x_col, y_col])
        if len(valid_rows) >= 2:
            return {
                "type": "bar",
                "title": f"{labels[y_col]} par {labels[x_col].lower()}",
                "description": "Classement ou comparaison directe à partir des données.",
                "x_column": x_col,
                "y_columns": [y_col],
                "kpis": [],
                "data": _sanitize_chart_rows(valid_rows, [x_col, y_col]),
                "data_columns": [x_col, y_col],
                "column_labels": labels,
            }

    # 6. Two numeric columns -> Scatter plot
    if len(numeric_cols) >= 2 and len(df) >= 3:
        x_col, y_col = numeric_cols[0], numeric_cols[1]
        valid_rows = df.dropna(subset=[x_col, y_col])
        if len(valid_rows) >= 3:
            return {
                "type": "scatter",
                "title": f"{labels[y_col]} en fonction de {labels[x_col].lower()}",
                "description": "Relation entre deux mesures numériques.",
                "x_column": x_col,
                "y_columns": [y_col],
                "kpis": [],
                "data": _sanitize_chart_rows(valid_rows, [x_col, y_col]),
                "data_columns": [x_col, y_col],
                "column_labels": labels,
            }

    # 7. Detailed records -> Readable table
    return {
        "type": "table",
        "title": "Résultats détaillés",
        "description": "Affichage tabulaire des enregistrements correspondants.",
        "x_column": None,
        "y_columns": [],
        "kpis": [],
        "data": _sanitize_chart_rows(df, all_cols),
        "data_columns": all_cols,
        "column_labels": labels,
    }

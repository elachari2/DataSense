"""Dataset profiling utilities."""

from typing import Any

import pandas as pd


def _canonicalize(value: Any) -> Any:
    """Convert nested or missing values into hashable representations."""
    if isinstance(value, dict):
        return tuple(
            sorted(
                (str(key), _canonicalize(item))
                for key, item in value.items()
            )
        )

    if isinstance(value, (list, tuple)):
        return tuple(_canonicalize(item) for item in value)

    if isinstance(value, set):
        return tuple(sorted(repr(_canonicalize(item)) for item in value))

    try:
        missing = pd.isna(value)
        if not hasattr(missing, "__len__") and bool(missing):
            return ("__MISSING__",)
    except (TypeError, ValueError):
        pass

    try:
        hash(value)
        return value
    except TypeError:
        return repr(value)


def _count_unique(series: pd.Series) -> int:
    """Count distinct non-missing values, including nested JSON values."""
    values = {
        _canonicalize(value)
        for value in series.tolist()
        if _canonicalize(value) != ("__MISSING__",)
    }
    return len(values)


def _count_duplicate_rows(data: pd.DataFrame) -> int:
    """Count duplicate rows, including rows containing nested values."""
    seen = set()
    duplicates = 0

    for row in data.itertuples(index=False, name=None):
        normalized_row = tuple(_canonicalize(value) for value in row)

        if normalized_row in seen:
            duplicates += 1
        else:
            seen.add(normalized_row)

    return duplicates


def profile_dataset(
    data: pd.DataFrame,
    preview_rows: int = 10,
) -> dict:
    """
    Analyze a DataFrame without modifying its contents.

    Returns dimensions, duplicate count, column statistics,
    a preview, and data-quality recommendations.
    """
    if not isinstance(data, pd.DataFrame):
        raise TypeError("data doit être un DataFrame pandas.")

    if not isinstance(preview_rows, int) or isinstance(preview_rows, bool):
        raise ValueError("preview_rows doit être un entier positif.")

    if preview_rows < 1:
        raise ValueError("preview_rows doit être supérieur ou égal à 1.")

    row_count, column_count = data.shape
    duplicate_rows = _count_duplicate_rows(data)

    columns = []
    recommendations = []

    for index in range(column_count):
        series = data.iloc[:, index]
        column_name = str(data.columns[index])

        missing_count = int(series.isna().sum())
        missing_percentage = (
            round(missing_count / row_count * 100, 2)
            if row_count > 0
            else 0.0
        )

        is_empty = bool(series.isna().all())
        unique_count = _count_unique(series)

        columns.append(
            {
                "name": column_name,
                "index": index,
                "dtype": str(series.dtype),
                "missing_count": missing_count,
                "missing_percentage": missing_percentage,
                "unique_count": unique_count,
                "is_empty": is_empty,
                "sample_values": series.dropna().head(3).tolist(),
            }
        )

        if is_empty:
            recommendations.append(
                f"La colonne « {column_name} » est entièrement vide."
            )
        elif missing_count > 0:
            recommendations.append(
                f"La colonne « {column_name} » contient "
                f"{missing_count} valeur(s) manquante(s)."
            )

    if duplicate_rows > 0:
        recommendations.append(
            f"Le dataset contient {duplicate_rows} ligne(s) dupliquée(s)."
        )

    if row_count == 0:
        recommendations.append("Le dataset ne contient aucune ligne.")

    if column_count == 0:
        recommendations.append("Le dataset ne contient aucune colonne.")

    return {
        "row_count": row_count,
        "column_count": column_count,
        "duplicate_rows": duplicate_rows,
        "columns": columns,
        "preview": data.head(preview_rows).copy(),
        "recommendations": recommendations,
    }
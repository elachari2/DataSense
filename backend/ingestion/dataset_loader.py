
"""Dataset loading utilities for CSV and JSON files."""

from io import BytesIO
from pathlib import Path
from typing import BinaryIO

import pandas as pd

from backend.config.settings import get_settings


class DatasetImportError(Exception):
    """Raised when a dataset cannot be imported."""


SUPPORTED_FORMATS = {".csv", ".json"}


def load_dataset(
    uploaded_file: BinaryIO,
    filename: str | None = None,
) -> pd.DataFrame:
    """
    Load a CSV or JSON dataset into a pandas DataFrame.

    Args:
        uploaded_file: Binary file-like object.
        filename: Original filename, used to detect the format.

    Returns:
        A pandas DataFrame containing the imported data.

    Raises:
        DatasetImportError: If the format is unsupported or the file is invalid.
    """
    if uploaded_file is None:
        raise DatasetImportError("Aucun fichier fourni.")

    if filename is None:
        filename = getattr(uploaded_file, "name", None)

    if not filename:
        raise DatasetImportError("Le nom du fichier est manquant.")

    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_FORMATS:
        raise DatasetImportError(
            f"Format non supporté : {extension or 'inconnu'}. "
            "Formats acceptés : CSV et JSON."
        )

    security = get_settings().security
    max_bytes = max(1, int(security.max_upload_mb)) * 1024 * 1024
    max_rows = max(1, int(security.max_dataset_rows))

    try:
        uploaded_file.seek(0)
        content = uploaded_file.read()

        if not content:
            raise DatasetImportError("Le fichier est vide.")

        if len(content) > max_bytes:
            raise DatasetImportError(
                f"Le fichier dépasse la taille maximale autorisée ({security.max_upload_mb} Mo)."
            )

        buffer = BytesIO(content)

        if extension == ".csv":
            data = pd.read_csv(buffer, encoding="utf-8-sig")
        else:
            try:
                data = pd.read_json(buffer)
            except ValueError:
                buffer.seek(0)
                data = pd.read_json(buffer, lines=True)

        if len(data.columns) == 0:
            raise DatasetImportError(
                "Le fichier ne contient aucune colonne exploitable."
            )

        if len(data) > max_rows:
            raise DatasetImportError(
                f"Le fichier contient trop de lignes (maximum autorisé : {max_rows:,}).".replace(",", " ")
            )

        return data

    except DatasetImportError:
        raise
    except pd.errors.EmptyDataError as exc:
        raise DatasetImportError("Le fichier ne contient aucune donnée.") from exc
    except (UnicodeDecodeError, pd.errors.ParserError, ValueError) as exc:
        raise DatasetImportError(
            "Le fichier est invalide ou son contenu ne correspond pas au format annoncé."
        ) from exc
    except (OSError, TypeError) as exc:
        raise DatasetImportError(
            "Une erreur est survenue pendant la lecture du fichier."
        ) from exc


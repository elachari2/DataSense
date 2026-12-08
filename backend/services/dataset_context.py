"""Immutable description of the server-configured dataset for one request."""

from dataclasses import dataclass
from typing import Literal

from backend.config.settings import Settings

DatasetMode = Literal["arxiv", "olist", "user"]


class DatasetContextMismatch(ValueError):
    """Raised when a request context differs from the server configuration."""


@dataclass(frozen=True)
class DatasetContext:
    database_name: str
    mode: DatasetMode
    allowed_tables: tuple[str, ...]
    allowed_schemas: tuple[str, ...] = ("public",)

    @classmethod
    def from_settings(cls, settings: Settings) -> "DatasetContext":
        database_name = settings.db.name.strip()
        allowed_tables = tuple(dict.fromkeys(settings.db.allowed_query_tables))
        table_names = set(allowed_tables)
        normalized_database = database_name.casefold().replace("-", "_")

        if (
            normalized_database == "olist"
            or normalized_database.startswith("olist_")
        ):
            mode: DatasetMode = "olist"
        elif "arxiv_papers" in table_names:
            mode = "arxiv"
        else:
            mode = "user"

        return cls(
            database_name=database_name,
            mode=mode,
            allowed_tables=allowed_tables,
        )

    def matches_settings(self, settings: Settings) -> bool:
        return self == self.from_settings(settings)

    @property
    def supports_paper_search(self) -> bool:
        return self.mode == "arxiv"

    def to_dict(self) -> dict[str, object]:
        return {
            "database_name": self.database_name,
            "mode": self.mode,
            "allowed_tables": list(self.allowed_tables),
            "allowed_schemas": list(self.allowed_schemas),
        }

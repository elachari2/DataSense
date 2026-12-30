"""
DataSense - Database Schema Introspection & Schema Linking Service.
Dynamically discovers PostgreSQL tables, columns, data types, keys, and foreign-key relationships.
Links natural language questions to the relevant sub-schema for focused LLM prompts.
"""

import logging
import re
import unicodedata
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from sqlalchemy import inspect

from backend.config.settings import Settings, get_settings
from backend.services.dataset_context import DatasetContext, DatasetContextMismatch
from src.db import get_engine

logger = logging.getLogger(__name__)

MAX_SCHEMA_CONTEXT_CHARS = 16000
_QUERY_STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "by",
    "combien",
    "dans",
    "de",
    "des",
    "do",
    "does",
    "du",
    "est",
    "et",
    "for",
    "from",
    "give",
    "how",
    "in",
    "is",
    "avec",
    "la",
    "le",
    "les",
    "me",
    "of",
    "on",
    "or",
    "par",
    "please",
    "pour",
    "show",
    "sont",
    "sur",
    "the",
    "to",
    "un",
    "une",
    "what",
    "quel",
    "quelle",
    "quels",
    "quelles",
    "when",
    "where",
    "which",
    "with",
    "ou",
}
# A generic "name" suffix should not pull in otherwise unrelated tables.
_LOW_INFORMATION_TERMS = {"name"}


def _normalize_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _normalize_token(token: str) -> str:
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 5 and token.endswith(("sses", "xes", "ches", "shes")):
        return token[:-2]
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def _tokens(value: str) -> set[str]:
    return {
        _normalize_token(token)
        for token in re.findall(r"[a-z0-9]+", _normalize_text(value))
        if len(token) >= 3
    }


def _is_numeric_type(type_name: str) -> bool:
    return re.search(
        r"\b(smallint|integer|bigint|numeric|decimal|real|double\s+precision|"
        r"float|money|smallserial|serial|bigserial|int2|int4|int8|float4|float8)\b",
        type_name.lower(),
    ) is not None


def _single_line(value: Optional[str]) -> Optional[str]:
    if not isinstance(value, str):
        return None
    normalized = " ".join(value.split())
    return normalized or None


class SchemaContextTooLarge(ValueError):
    """Raised when the selected schema cannot safely fit in an LLM request."""


@dataclass
class ColumnMetadata:
    name: str
    type_name: str
    nullable: bool
    is_primary_key: bool
    description: Optional[str] = None


@dataclass
class ForeignKeyMetadata:
    constrained_table: str
    constrained_column: str
    referred_table: str
    referred_column: str

    def __str__(self) -> str:
        return f"{self.constrained_table}.{self.constrained_column} -> {self.referred_table}.{self.referred_column}"


@dataclass
class TableMetadata:
    name: str
    columns: Dict[str, ColumnMetadata] = field(default_factory=dict)
    primary_keys: List[str] = field(default_factory=list)
    foreign_keys: List[ForeignKeyMetadata] = field(default_factory=list)
    description: Optional[str] = None

    def to_ddl_summary(
        self,
        visible_tables: Optional[set[str]] = None,
        schema_name: Optional[str] = None,
    ) -> str:
        cols = []
        for col_name, col in self.columns.items():
            attributes = []
            if col.is_primary_key:
                attributes.append("PK")
            if not col.nullable:
                attributes.append("NOT NULL")
            suffix = f" [{', '.join(attributes)}]" if attributes else ""
            description = _single_line(col.description)
            comment = f" -- DESCRIPTION: {description}" if description else ""
            cols.append(f"  - {col_name}: {col.type_name}{suffix}{comment}")
        
        fks = []
        for fk in self.foreign_keys:
            if visible_tables is not None and fk.referred_table not in visible_tables:
                continue
            fks.append(f"  * FK: {fk.constrained_column} REFERENCES {fk.referred_table}({fk.referred_column})")
        
        description = _single_line(self.description)
        table_comment = f" -- DESCRIPTION: {description}" if description else ""
        qualified_name = (
            f"{schema_name}.{self.name}"
            if schema_name and schema_name != "public"
            else self.name
        )
        text = f"TABLE {qualified_name}{table_comment}:\n" + "\n".join(cols)
        if fks:
            text += "\n" + "\n".join(fks)
        return text


@dataclass
class DatabaseSchema:
    tables: Dict[str, TableMetadata] = field(default_factory=dict)
    foreign_keys: List[ForeignKeyMetadata] = field(default_factory=list)

    def get_full_schema_summary(self) -> str:
        return "\n\n".join(t.to_ddl_summary() for t in self.tables.values())

    def get_focused_schema_summary(
        self,
        table_names: List[str],
        schema_name: Optional[str] = None,
    ) -> str:
        selected = [self.tables[t] for t in table_names if t in self.tables]
        if not selected:
            return ""
        visible_tables = {table.name for table in selected}
        return "\n\n".join(
            table.to_ddl_summary(visible_tables, schema_name=schema_name)
            for table in selected
        )


@dataclass
class SchemaLinkingResult:
    question: str
    relevant_tables: List[str]
    relevant_columns: Dict[str, List[str]]
    relevant_relationships: List[str]
    detected_operations: List[str]
    context_schema_ddl: str
    ambiguities: List[str] = field(default_factory=list)
    has_queryable_tables: bool = False


class SchemaInspector:
    """Introspects the live PostgreSQL schema dynamically via SQLAlchemy."""

    def __init__(self, engine=None):
        self.engine = engine or get_engine()
        self._cached_schema: Optional[DatabaseSchema] = None
        self._cached_schemas: Dict[str, DatabaseSchema] = {}

    def introspect(
        self,
        force_refresh: bool = False,
        schema: str = "public",
    ) -> DatabaseSchema:
        """Dynamically inspects PostgreSQL to extract tables, columns, PKs, and FKs."""
        if schema == "public" and self._cached_schema is not None and not force_refresh:
            return self._cached_schema
        if schema != "public" and schema in self._cached_schemas and not force_refresh:
            return self._cached_schemas[schema]

        inspector = inspect(self.engine)
        table_names = inspector.get_table_names(schema=schema)
        
        db_schema = DatabaseSchema()

        for table_name in table_names:
            table_comment = inspector.get_table_comment(
                table_name,
                schema=schema,
            )
            table_description = (
                table_comment.get("text")
                if isinstance(table_comment, dict)
                else None
            )
            table_meta = TableMetadata(
                name=table_name,
                description=_single_line(table_description),
            )
            pk_kwargs = {"schema": schema} if schema != "public" else {}
            pks = inspector.get_pk_constraint(table_name, **pk_kwargs).get(
                "constrained_columns", []
            )
            table_meta.primary_keys = pks

            col_kwargs = {"schema": schema} if schema != "public" else {}
            for col in inspector.get_columns(table_name, **col_kwargs):
                c_name = col["name"]
                table_meta.columns[c_name] = ColumnMetadata(
                    name=c_name,
                    type_name=str(col["type"]),
                    nullable=bool(col.get("nullable", True)),
                    is_primary_key=c_name in pks,
                    description=_single_line(col.get("comment"))
                )

            fk_kwargs = {"schema": schema} if schema != "public" else {}
            for fk in inspector.get_foreign_keys(table_name, **fk_kwargs):
                for constrained_col, referred_col in zip(
                    fk["constrained_columns"], fk["referred_columns"]
                ):
                    fk_meta = ForeignKeyMetadata(
                        constrained_table=table_name,
                        constrained_column=constrained_col,
                        referred_table=fk["referred_table"],
                        referred_column=referred_col
                    )
                    table_meta.foreign_keys.append(fk_meta)
                    db_schema.foreign_keys.append(fk_meta)

            db_schema.tables[table_name] = table_meta

        if schema == "public":
            self._cached_schema = db_schema
        else:
            self._cached_schemas[schema] = db_schema
        return db_schema


class SchemaLinker:
    """
    Performs Schema Linking: maps user natural language questions to the relevant
    tables, columns, and relationships in the PostgreSQL database.
    """

    # Domain vocabulary is limited to the configured arXiv dataset.
    KEYWORD_MAPPINGS = {
        "arxiv_papers": [
            "arxiv", "paper", "papers", "publication", "publications", "article",
            "articles", "auteur", "auteurs", "author", "authors", "titre", "title",
            "abstract", "résumé", "resume", "categorie", "catégorie",
            "category", "categories", "doi", "journal", "version", "versions", "soumission",
            "submitter", "update_date", "update date", "mise à jour", "année",
            "annee", "year",
        ]
    }

    OLIST_KEYWORD_MAPPINGS = {
        "orders": [
            "commande", "commandes", "order", "orders",
            "achat", "achats", "livraison", "livraisons",
        ],
        "customers": [
            "client", "clients", "customer", "customers",
            "acheteur", "acheteurs",
        ],
        "order_items": [
            "article", "articles", "produit", "produits",
            "product", "products", "vendeur", "vendeurs",
            "seller", "sellers",
        ],
        "order_payments": [
            "paiement", "paiements", "payment", "payments",
            "montant payé", "type de paiement",
        ],
        "order_reviews": [
            "avis", "commentaire", "commentaires",
            "review", "reviews", "évaluation", "évaluations",
            "note", "notes",
        ],
    }

    OPERATION_PATTERNS = {
        "COUNT": [r"\bhow many\b", r"\bcombien\b", r"\bnombre\b", r"\bcount\b", r"\btotal number\b"],
        "SUM": [r"\btotal\b", r"\bsum\b", r"\bsomme\b", r"\brevenue\b", r"\bchiffre d'affaires\b", r"\bmontant\b"],
        "AVG": [r"\baverage\b", r"\bmoyenne\b", r"\bmoyen\b", r"\bmean\b"],
        "MAX": [r"\bhighest\b", r"\bmax\b", r"\bmaximum\b", r"\bplus grand\b", r"\bplus cher\b"],
        "MIN": [r"\blowest\b", r"\bmin\b", r"\bminimum\b", r"\bmoins cher\b"],
        "TOP_N": [r"\btop\s*\d+\b", r"\bles\s*\d+\b", r"\bpremier\b", r"\bpremiers\b", r"\branking\b"],
        "GROUP_BY": [r"\bby\b", r"\bpar\b", r"\bper\b", r"\brepartition\b", r"\bdistribution\b"]
    }

    def __init__(
        self,
        inspector: Optional[SchemaInspector] = None,
        settings: Optional[Settings] = None,
    ):
        self.inspector = inspector or SchemaInspector()
        self.settings = settings or get_settings()

    def link(
        self,
        question: str,
        dataset_context: Optional[DatasetContext] = None,
        *,
        allow_single_table_fallback: bool = False,
    ) -> SchemaLinkingResult:
        """
        Analyzes the user question and maps it to the relevant PostgreSQL schema subset.
        Validates selected tables and columns against the live database metadata.
        """
        active_context = dataset_context or DatasetContext.from_settings(self.settings)
        if not active_context.matches_settings(self.settings):
            raise DatasetContextMismatch(
                "The dataset context does not match server settings."
            )

        schema_name = (
            active_context.allowed_schemas[0]
            if getattr(active_context, "allowed_schemas", ("public",))
            else "public"
        )
        schema = (
            self.inspector.introspect(force_refresh=True)
            if schema_name == "public"
            else self.inspector.introspect(force_refresh=True, schema=schema_name)
        )
        queryable_tables = set(active_context.allowed_tables)
        all_tables = [
            table_name
            for table_name in schema.tables
            if table_name in queryable_tables
        ]

        query_terms = _tokens(question) - _QUERY_STOP_WORDS
        normalized_question = " ".join(
            _normalize_text(question.replace("_", " ").replace("-", " ")).split()
        )

        def identifier_is_mentioned(identifier: str) -> bool:
            normalized_identifier = " ".join(
                _normalize_text(
                    identifier.replace("_", " ").replace("-", " ")
                ).split()
            )
            if len(normalized_identifier.replace(" ", "")) < 3:
                return False
            variants = {normalized_identifier}
            words = normalized_identifier.split()
            last_word = words[-1]
            if last_word.endswith("ies") and len(last_word) > 3:
                variants.add(" ".join([*words[:-1], last_word[:-3] + "y"]))
            elif last_word.endswith("s") and not last_word.endswith("ss"):
                variants.add(" ".join([*words[:-1], last_word[:-1]]))
            elif len(last_word) > 2:
                variants.add(" ".join([*words[:-1], last_word + "s"]))
            return any(
                re.search(
                    r"(?<!\w)" + re.escape(variant) + r"(?!\w)",
                    normalized_question,
                )
                is not None
                for variant in variants
            )

        candidate_tables: List[str] = []
        explicit_tables: set[str] = set()
        matched_columns: Dict[str, set[str]] = {}
        strong_column_matches: Dict[str, set[str]] = {}
        ambiguous_column_owners: Dict[str, set[str]] = defaultdict(set)
        ambiguous_term_owners: Dict[str, set[str]] = defaultdict(set)
        table_query_terms = query_terms - _LOW_INFORMATION_TERMS

        for table_name in all_tables:
            table = schema.tables[table_name]
            table_name_tokens = _tokens(table_name)
            table_name_match = bool(table_name_tokens & table_query_terms)
            if identifier_is_mentioned(table_name) or table_name_match:
                explicit_tables.add(table_name)

            description_match = bool(
                _tokens(table.description or "") & table_query_terms
            )
            column_hits: set[str] = set()
            strong_column_hits: set[str] = set()
            column_name_hits: set[str] = set()
            for column_name, column in table.columns.items():
                column_tokens = _tokens(column_name)
                description_tokens = _tokens(column.description or "")
                name_match = bool(column_tokens & query_terms)
                description_match_for_column = bool(
                    description_tokens & query_terms
                )
                for term in column_tokens & query_terms:
                    ambiguous_term_owners[term].add(table_name)
                if name_match or description_match_for_column:
                    column_hits.add(column_name)
                if (
                    column_tokens & table_query_terms
                    or description_tokens & table_query_terms
                ):
                    strong_column_hits.add(column_name)
                if name_match:
                    column_name_hits.add(column_name)
                    ambiguous_column_owners[
                        " ".join(
                            _normalize_text(
                                column_name.replace("_", " ").replace("-", " ")
                            ).split()
                        )
                    ].add(table_name)

            if (
                table_name_match
                or description_match
                or column_hits
                or identifier_is_mentioned(table_name)
            ):
                candidate_tables.append(table_name)
                matched_columns[table_name] = column_hits
                strong_column_matches[table_name] = strong_column_hits

        # Keep domain aliases isolated to their corresponding dataset modes.
        if active_context.mode == "arxiv":
            for table_name, keywords in self.KEYWORD_MAPPINGS.items():
                if (
                    table_name in all_tables
                    and table_name not in candidate_tables
                    and any(identifier_is_mentioned(keyword) for keyword in keywords)
                ):
                    candidate_tables.append(table_name)
                    explicit_tables.add(table_name)
                    matched_columns[table_name] = set()
                    strong_column_matches[table_name] = set()
        elif active_context.mode == "olist":
            for table_name, keywords in self.OLIST_KEYWORD_MAPPINGS.items():
                if (
                    table_name in all_tables
                    and table_name not in candidate_tables
                    and any(identifier_is_mentioned(keyword) for keyword in keywords)
                ):
                    candidate_tables.append(table_name)
                    explicit_tables.add(table_name)
                    matched_columns[table_name] = set()
                    strong_column_matches[table_name] = set()
        elif (
            active_context.mode == "user"
            and schema_name == "user_datasets"
            and len(all_tables) == 1
            and not candidate_tables
        ):
            generic_dataset_terms = (
                "dataset", "table", "ligne", "lignes", "row", "rows",
                "colonne", "colonnes", "column", "columns", "fichier", "file",
                "donnees", "data", "aperçu", "apercu", "echantillon", "sample",
            )
            if allow_single_table_fallback or any(
                identifier_is_mentioned(term) for term in generic_dataset_terms
            ):
                only_table = all_tables[0]
                candidate_tables.append(only_table)
                explicit_tables.add(only_table)
                matched_columns[only_table] = set()
                strong_column_matches[only_table] = set()

        ambiguous_columns = [
            (column_name, owners)
            for column_name, owners in ambiguous_column_owners.items()
            if len(owners) > 1 and not owners.intersection(explicit_tables)
        ]
        ambiguous_terms = [
            (term, owners)
            for term, owners in ambiguous_term_owners.items()
            if len(owners) > 1 and not owners.intersection(explicit_tables)
        ]
        ambiguous_names = {name for name, _ in ambiguous_columns}
        shared_column_names = {
            name
            for name, owners in ambiguous_column_owners.items()
            if len(owners) > 1
        }

        if explicit_tables:
            candidate_tables = [
                table_name
                for table_name in candidate_tables
                if table_name in explicit_tables
                or any(
                    " ".join(
                        _normalize_text(
                            column_name.replace("_", " ").replace("-", " ")
                        ).split()
                    )
                    not in shared_column_names
                    for column_name in strong_column_matches.get(table_name, set())
                )
                or bool(
                    _tokens(schema.tables[table_name].description or "")
                    & table_query_terms
                )
            ]

        detected_operations = []
        normalized_q = _normalize_text(question.replace("_", " ").replace("-", " "))
        for op, patterns in self.OPERATION_PATTERNS.items():
            for pat in patterns:
                if re.search(pat, normalized_q):
                    detected_operations.append(op)
                    break

        row_count_question = (
            "COUNT" in detected_operations
            and re.search(
                r"\b(how many|combien|nombre|total number)\b",
                normalized_q,
            )
            is not None
        )
        has_numeric_aggregate = "AVG" in detected_operations or (
            "SUM" in detected_operations and not row_count_question
        )
        # Olist: resolve explicit payment-amount wording to payment_value.
        if (
            active_context.mode == "olist"
            and has_numeric_aggregate
            and "order_payments" in candidate_tables
            and "payment_value" in schema.tables["order_payments"].columns
            and re.search(r"\b(montant|valeur|amount|value)\b", normalized_q)
        ):
            matched_columns.setdefault("order_payments", set()).add(
                "payment_value"
            )

        aggregate_columns = {
            (table_name, column_name)
            for table_name in candidate_tables
            for column_name, column in schema.tables[table_name].columns.items()
            if has_numeric_aggregate
            and _is_numeric_type(column.type_name)
            and not column.is_primary_key
            and not re.search(r"(^|_)id($|_)", _normalize_text(column_name))
        }
        directly_matched_numeric_columns = {
            (table_name, column_name)
            for table_name in candidate_tables
            for column_name in matched_columns.get(table_name, set())
            if (table_name, column_name) in aggregate_columns
        }
        aggregate_ambiguity = None
        if (
            has_numeric_aggregate
            and len(aggregate_columns) > 1
            and not directly_matched_numeric_columns
        ):
            candidates = ", ".join(
                f"{table_name}.{column_name}"
                for table_name, column_name in sorted(aggregate_columns)[:5]
            )
            if len(aggregate_columns) > 5:
                candidates += ", ..."
            aggregate_ambiguity = (
                "Plusieurs mesures numériques peuvent répondre à cette "
                f"agrégation ({candidates}); précisez la mesure souhaitée."
            )

        ambiguities = [
            "La colonne « "
            + column_name
            + " » correspond à plusieurs tables ("
            + ", ".join(sorted(owners))
            + "); précisez la table souhaitée."
            for column_name, owners in ambiguous_columns
        ]
        ambiguous_column_terms = {
            token
            for column_name in ambiguous_names
            for token in _tokens(column_name)
        }
        ambiguities.extend(
            "Le terme « "
            + term
            + " » correspond à plusieurs tables ("
            + ", ".join(sorted(owners))
            + "); précisez la table souhaitée."
            for term, owners in ambiguous_terms
            if term not in ambiguous_column_terms
        )
        if aggregate_ambiguity:
            ambiguities.append(aggregate_ambiguity)

        relevant_tables = list(candidate_tables)

        # Preserve shortest known FK paths between independently matched tables.
        foreign_key_candidates = list(schema.foreign_keys)
        for table in schema.tables.values():
            foreign_key_candidates.extend(table.foreign_keys)
        foreign_keys = []
        seen_foreign_keys = set()
        for foreign_key in foreign_key_candidates:
            key = (
                foreign_key.constrained_table,
                foreign_key.constrained_column,
                foreign_key.referred_table,
                foreign_key.referred_column,
            )
            if key not in seen_foreign_keys:
                seen_foreign_keys.add(key)
                foreign_keys.append(foreign_key)
        allowed = set(all_tables)
        adjacency: Dict[str, List[str]] = {
            table_name: [] for table_name in all_tables
        }
        for foreign_key in foreign_keys:
            if (
                foreign_key.constrained_table in allowed
                and foreign_key.referred_table in allowed
            ):
                if foreign_key.referred_table not in adjacency[foreign_key.constrained_table]:
                    adjacency[foreign_key.constrained_table].append(
                        foreign_key.referred_table
                    )
                if foreign_key.constrained_table not in adjacency[foreign_key.referred_table]:
                    adjacency[foreign_key.referred_table].append(
                        foreign_key.constrained_table
                    )

        def shortest_path(start: str, target: str) -> List[str]:
            queue = deque([start])
            previous: Dict[str, Optional[str]] = {start: None}
            while queue:
                current = queue.popleft()
                if current == target:
                    path = []
                    while current is not None:
                        path.append(current)
                        current = previous[current]
                    return list(reversed(path))
                for neighbor in adjacency[current]:
                    if neighbor not in previous:
                        previous[neighbor] = current
                        queue.append(neighbor)
            return []

        selected = set(relevant_tables)
        if not ambiguities:
            for index, start in enumerate(relevant_tables):
                for target in relevant_tables[index + 1:]:
                    selected.update(shortest_path(start, target))
        relevant_tables = [
            table_name for table_name in all_tables if table_name in selected
        ]
        if not ambiguities and len(relevant_tables) > 1:
            unvisited = set(relevant_tables)
            components = []
            while unvisited:
                start = min(unvisited)
                queue = deque([start])
                component = set()
                while queue:
                    current = queue.popleft()
                    if current not in unvisited:
                        continue
                    unvisited.remove(current)
                    component.add(current)
                    queue.extend(
                        neighbor
                        for neighbor in adjacency[current]
                        if neighbor in unvisited
                    )
                components.append(component)

            if len(components) > 1:
                component_text = "; ".join(
                    ", ".join(sorted(component))
                    for component in components
                )
                ambiguities.append(
                    "Aucune relation connue ne relie toutes les tables candidates "
                    f"({component_text}); précisez la relation ou la table à analyser."
                )

        # Include directly matched columns plus keys needed to express known joins.
        selected_columns: Dict[str, set[str]] = {
            table_name: set(matched_columns.get(table_name, set()))
            for table_name in relevant_tables
        }
        for table_name in relevant_tables:
            selected_columns[table_name].update(
                schema.tables[table_name].primary_keys
            )

        # 2. Identify relevant relationships for joined tables
        relevant_relationships: List[str] = []
        for fk in foreign_keys:
            if fk.constrained_table in relevant_tables and fk.referred_table in relevant_tables:
                rel_str = f"{fk.constrained_table}.{fk.constrained_column} = {fk.referred_table}.{fk.referred_column}"
                if rel_str not in relevant_relationships:
                    relevant_relationships.append(rel_str)
                selected_columns[fk.constrained_table].add(fk.constrained_column)
                selected_columns[fk.referred_table].add(fk.referred_column)

        # 3. Include numeric measures for aggregation questions.
        for table_name, column_name in aggregate_columns:
            if table_name in selected_columns:
                selected_columns[table_name].add(column_name)

        # 4. Detect candidate columns per relevant table
        relevant_columns: Dict[str, List[str]] = {}
        for t_name in relevant_tables:
            table_meta = schema.tables.get(t_name)
            if not table_meta:
                continue
            relevant_columns[t_name] = [
                column_name
                for column_name in table_meta.columns
                if column_name in selected_columns[t_name]
            ]

        # 5. Build focused schema DDL text
        context_schema_ddl = (
            ""
            if ambiguities
            else schema.get_focused_schema_summary(
                relevant_tables,
                schema_name=schema_name if schema_name != "public" else None,
            )
        )
        if len(context_schema_ddl) > MAX_SCHEMA_CONTEXT_CHARS:
            raise SchemaContextTooLarge(
                "The selected database schema exceeds the safe prompt size."
            )

        return SchemaLinkingResult(
            question=question,
            relevant_tables=relevant_tables,
            relevant_columns=relevant_columns,
            relevant_relationships=relevant_relationships,
            detected_operations=detected_operations,
            context_schema_ddl=context_schema_ddl,
            ambiguities=ambiguities,
            has_queryable_tables=bool(all_tables),
        )


_schema_linker_instance: Optional[SchemaLinker] = None


def get_schema_linker() -> SchemaLinker:
    """Returns singleton SchemaLinker instance."""
    global _schema_linker_instance
    if _schema_linker_instance is None:
        _schema_linker_instance = SchemaLinker()
    return _schema_linker_instance

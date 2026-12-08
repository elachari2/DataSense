import logging

import pandas as pd
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from backend.config.settings import get_settings
from backend.database.query_executor import get_query_executor
from backend.services.llm_service import (
    gemini_error_message,
    get_llm_service,
)
from backend.services.question_orchestrator import get_question_orchestrator
from backend.services.semantic_search_service import get_semantic_search_service
from backend.services.dataset_context import DatasetContext
from backend.services.schema_linking import SchemaInspector
from src.db import test_connection


logger = logging.getLogger(__name__)
settings = get_settings()
dataset_context = DatasetContext.from_settings(settings)
DATASET_MODE_LABELS = {
    "arxiv": "Publications arXiv",
    "olist": "Olist e-commerce",
    "user": "Dataset utilisateur",
}


st.set_page_config(
    page_title="DataSense",
    page_icon=":material/analytics:",
    layout="wide",
)


@st.cache_data(ttl=60, show_spinner=False)
def _database_status():
    try:
        _, has_vector = test_connection()
    except Exception as error:
        logger.warning(
            "Database health check failed: exception=%s",
            type(error).__name__,
        )
        return False, False, None

    if not has_vector or not dataset_context.supports_paper_search:
        return True, False, None

    try:
        readiness = get_semantic_search_service().readiness()
    except Exception as error:
        logger.warning(
            "Semantic readiness check failed: exception=%s",
            type(error).__name__,
        )
        return True, True, None
    return True, True, readiness


@st.cache_data(ttl=60, show_spinner=False)
def _active_schema_metadata(
    database_name: str,
    allowed_tables: tuple[str, ...],
) -> dict:
    schema = SchemaInspector().introspect()
    tables = []
    missing_tables = []
    allowed_table_names = set(allowed_tables)

    for table_name in allowed_tables:
        table = schema.tables.get(table_name)
        if table is None:
            missing_tables.append(table_name)
            continue

        columns = [
            {
                "Colonne": column_name,
                "Type": column.type_name,
                "Nullable": column.nullable,
                "Clé primaire": column.is_primary_key,
                "Description": column.description or "",
            }
            for column_name, column in table.columns.items()
        ]
        relationships = [
            (
                f"{foreign_key.constrained_column} → "
                f"{foreign_key.referred_table}.{foreign_key.referred_column}"
            )
            for foreign_key in table.foreign_keys
            if foreign_key.referred_table in allowed_table_names
        ]
        tables.append(
            {
                "name": table.name,
                "description": table.description or "",
                "columns": columns,
                "column_names": list(table.columns),
                "relationships": relationships,
            }
        )

    return {
        "database_name": database_name,
        "tables": tables,
        "missing_tables": missing_tables,
    }


def _load_active_schema():
    try:
        return _active_schema_metadata(
            dataset_context.database_name,
            dataset_context.allowed_tables,
        )
    except SQLAlchemyError as error:
        logger.warning(
            "Dataset schema lookup failed: exception=%s",
            type(error).__name__,
        )
        st.warning(
            "Le schéma du dataset actif est momentanément indisponible."
        )
        return None


def _quoted_table_name(table_name: str) -> str:
    return '"' + table_name.replace('"', '""') + '"'


def _count_authorized_rows(tables: list[dict]) -> dict:
    counts = {}
    errors = {}
    executor = get_query_executor()

    with st.status("Comptage des lignes...", expanded=False) as status:
        progress = st.progress(0.0)
        for index, table in enumerate(tables):
            table_name = table["name"]
            status.update(label=f"Comptage de {table_name}...")
            sql = (
                "SELECT COUNT(*) AS row_count FROM public."
                f"{_quoted_table_name(table_name)}"
            )
            result = executor.execute(sql, dataset_context=dataset_context)
            if (
                result.success
                and result.data is not None
                and not result.data.empty
            ):
                counts[table_name] = int(result.data.iloc[0]["row_count"])
            else:
                errors[table_name] = result.error_code or "query_failed"
            progress.progress((index + 1) / len(tables))
        status.update(
            label=(
                "Comptage terminé."
                if not errors
                else "Comptage terminé avec des tables indisponibles."
            ),
            state="complete" if not errors else "error",
        )

    return {
        "database_name": dataset_context.database_name,
        "counts": counts,
        "errors": errors,
    }


def _format_number(value: int) -> str:
    return f"{value:,}".replace(",", " ")


def _render_chart(data: pd.DataFrame, message_index: int) -> None:
    if len(data) < 2:
        return

    numeric_columns = [
        column
        for column in data.columns
        if pd.api.types.is_numeric_dtype(data[column])
        and not pd.api.types.is_bool_dtype(data[column])
    ]
    date_columns = [
        column
        for column in data.columns
        if pd.api.types.is_datetime64_any_dtype(data[column])
    ]
    category_columns = [
        column
        for column in data.columns
        if column not in numeric_columns and column not in date_columns
        and data[column].nunique(dropna=True) <= 30
    ]

    chart_types = []
    if category_columns and numeric_columns:
        chart_types.append("Barres")
    if date_columns and numeric_columns:
        chart_types.append("Courbe")
    if len(numeric_columns) >= 2:
        chart_types.append("Nuage de points")
    if not chart_types:
        return

    st.subheader("Visualisation")
    chart_type = st.selectbox(
        "Type de graphique",
        ["Aucun"] + chart_types,
        key=f"chart_type_{message_index}",
    )
    if chart_type == "Aucun":
        return

    if chart_type == "Barres":
        x_column = st.selectbox(
            "Dimension",
            category_columns,
            key=f"chart_x_{message_index}",
        )
        y_column = st.selectbox(
            "Mesure",
            numeric_columns,
            key=f"chart_y_{message_index}",
        )
        st.bar_chart(
            data,
            x=x_column,
            y=y_column,
            alt=f"{y_column} par {x_column}",
        )
    elif chart_type == "Courbe":
        x_column = st.selectbox(
            "Axe temporel",
            date_columns,
            key=f"chart_x_{message_index}",
        )
        y_column = st.selectbox(
            "Mesure",
            numeric_columns,
            key=f"chart_y_{message_index}",
        )
        st.line_chart(
            data.sort_values(x_column),
            x=x_column,
            y=y_column,
            alt=f"Évolution de {y_column} selon {x_column}",
        )
    else:
        x_column = st.selectbox(
            "Axe X",
            numeric_columns,
            key=f"chart_x_{message_index}",
        )
        y_choices = [column for column in numeric_columns if column != x_column]
        y_column = st.selectbox(
            "Axe Y",
            y_choices,
            key=f"chart_y_{message_index}",
        )
        st.scatter_chart(
            data,
            x=x_column,
            y=y_column,
            alt=f"Relation entre {x_column} et {y_column}",
        )


def _render_semantic_evidence(results) -> None:
    if not results:
        return

    with st.expander("Articles pertinents"):
        for paper in results:
            metadata = [
                f"Similarité : {paper['similarity']:.3f}",
                f"arXiv : {paper['arxiv_id']}",
            ]
            st.caption(" · ".join(metadata))
            st.markdown(f"**{paper['title']}**")
            st.text(paper["abstract"])


def _render_response(response, message_index: int) -> None:
    intent_labels = {
        "sql": "SQL",
        "semantic": "Recherche sémantique",
        "mixed": "SQL + recherche sémantique",
    }
    st.caption(
        f"Traitement : {intent_labels.get(response.intent, 'Analyse')} · "
        f"Statut : {response.status}"
    )

    if response.status == "clarification_required":
        st.warning(response.explanation or "Merci de préciser votre question.")
        return
    if response.status == "security_rejected":
        st.error("La requête a été refusée par le contrôle de sécurité SQL.")
        return
    if response.status == "unsupported":
        st.info(response.explanation or "Cette question ne peut pas être traitée.")
        return
    if response.status == "error" and not response.answer:
        if response.error_code and response.error_code.startswith("GEMINI_"):
            st.error(
                gemini_error_message(
                    response.error_code,
                    response.provider_status,
                )
            )
        elif response.error_code == "INTENT_CLASSIFICATION_ERROR":
            st.error(
                "Gemini n'a pas fourni un classement de question valide. "
                "Réessayez avec une question plus précise."
            )
        elif response.error_code == "SEMANTIC_TABLE_MISSING":
            st.error(
                "La table public.papers_semantic n'est pas initialisée."
            )
        elif response.error_code == "PGVECTOR_UNAVAILABLE":
            st.error("L'extension ou l'opérateur pgvector est indisponible.")
        elif response.error_code == "SEMANTIC_DATABASE_UNAVAILABLE":
            st.error("La base PostgreSQL de recherche est indisponible.")
        elif response.error_code == "SEMANTIC_RESPONSE_INVALID":
            st.error("Le service de recherche a retourné un résultat invalide.")
        elif response.error_code == "SEMANTIC_SEARCH_ERROR":
            st.error("La recherche dans les résumés a échoué.")
        elif response.error_code == "ANSWER_GENERATION_ERROR":
            st.error(
                "La recherche est terminée, mais Gemini n'a pas pu synthétiser "
                "les résultats."
            )
        else:
            st.error(
                response.explanation
                or "Le traitement a échoué. Vérifiez les logs du backend."
            )
        return
    if response.status == "execution_error" and not response.answer:
        st.error("La requête SQL n'a pas pu être exécutée.")

    if response.status == "partial":
        st.warning("Certains résultats ne sont pas disponibles.")

    if response.answer:
        st.markdown(response.answer)
    elif response.explanation:
        st.markdown(response.explanation)

    execution = response.execution_result
    if execution is not None:
        metric_columns = st.columns(3)
        metric_columns[0].metric("Lignes retournées", execution.row_count)
        metric_columns[1].metric(
            "Temps SQL",
            f"{execution.execution_time_seconds:.3f} s",
        )
        metric_columns[2].metric(
            "Temps total",
            f"{response.total_duration_seconds:.2f} s",
        )

        if not execution.success:
            st.warning("Les résultats SQL ne sont pas disponibles.")
        elif execution.data is not None and not execution.data.empty:
            st.dataframe(
                execution.data,
                width="stretch",
                hide_index=True,
                alt="Résultats de la requête SQL",
            )
            _render_chart(execution.data, message_index)
        else:
            st.info("La requête n'a retourné aucun enregistrement.")

    if response.sql and response.is_valid_sql:
        with st.expander("Consulter la requête SQL"):
            st.code(response.sql, language="sql")

    _render_semantic_evidence(response.semantic_results or [])


def _append_question(question: str) -> None:
    messages = st.session_state.conversation
    messages.append({"role": "user", "content": question})
    st.session_state.message_counter += 1
    message_id = st.session_state.message_counter

    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        try:
            with st.spinner("Analyse de votre question..."):
                response = get_question_orchestrator().process_question(
                    question,
                    execute=True,
                )
            _render_response(response, message_id)
            messages.append(
                {
                    "role": "assistant",
                    "response": response,
                    "chart_id": message_id,
                }
            )
        except Exception as error:
            logger.error(
                "Question orchestration failed: exception=%s",
                type(error).__name__,
            )
            message = (
                "Le service d'analyse est temporairement indisponible. "
                "Veuillez réessayer."
            )
            st.error(message)
            messages.append({"role": "assistant", "content": message})


if "conversation" not in st.session_state:
    st.session_state.conversation = []
if "message_counter" not in st.session_state:
    st.session_state.message_counter = 0
if "workspace_page" not in st.session_state:
    st.session_state.workspace_page = "Vue d’ensemble"


def _render_sidebar() -> None:
    with st.sidebar:
        st.title("DataSense")
        st.caption("Assistant d’analyse de données")
        st.divider()

        st.subheader("Dataset actif")
        st.markdown(
            f"**{DATASET_MODE_LABELS[dataset_context.mode]}**"
        )
        st.caption(
            f"Base `{dataset_context.database_name}` · "
            f"mode `{dataset_context.mode}`"
        )

        st.subheader("État du service")
        database_available, vector_available, semantic_readiness = (
            _database_status()
        )
        if not database_available:
            st.warning("Base de données momentanément indisponible")
        else:
            st.success("Base de données disponible")
            if dataset_context.supports_paper_search:
                if not vector_available:
                    st.warning("Extension de recherche vectorielle non détectée")
                elif semantic_readiness is None:
                    st.warning("État de la recherche sémantique non vérifié")
                elif not semantic_readiness.table_exists:
                    st.warning("Table public.papers_semantic absente")
                elif not semantic_readiness.has_embeddings:
                    st.warning("Table sémantique présente, embeddings absents")
                elif semantic_readiness.embedding_dimension != 384:
                    st.warning(
                        "Dimension des embeddings incorrecte : "
                        f"{semantic_readiness.embedding_dimension or 'inconnue'}"
                    )
                else:
                    st.success("Recherche d'articles prête (embeddings 384D)")
            else:
                st.caption(
                    "La recherche sémantique arXiv est réservée au mode arXiv."
                )

        st.caption(f"Modèle principal configuré : {settings.llm.model}")
        if st.button("Tester Gemini", width="stretch"):
            try:
                with st.spinner("Vérification de Gemini..."):
                    status = get_llm_service().test_connectivity()
                if status["success"]:
                    st.success(f"Gemini est disponible via {status['model']}.")
                else:
                    st.warning(
                        gemini_error_message(
                            status.get("error_code"),
                            status.get("provider_status"),
                        )
                    )
            except Exception as error:
                logger.warning(
                    "Gemini connectivity check failed: exception=%s",
                    type(error).__name__,
                )
                st.warning("Gemini est momentanément indisponible.")

        st.divider()
        if st.button(
            "Nouvelle conversation",
            key="new_conversation",
            type="primary",
            width="stretch",
        ):
            st.session_state.conversation = []
            st.rerun()

        st.subheader("Questions récentes")
        user_messages = [
            message["content"]
            for message in st.session_state.conversation
            if message["role"] == "user"
        ]
        if user_messages:
            for question in reversed(user_messages[-8:]):
                st.caption(f"· {question}")
        else:
            st.caption("Votre historique apparaîtra ici.")


def _render_dataset_overview(metadata: dict) -> None:
    tables = metadata["tables"]
    row_record = st.session_state.get("dataset_row_counts")
    if (
        row_record
        and row_record["database_name"] == dataset_context.database_name
    ):
        row_counts = row_record["counts"]
        row_errors = row_record["errors"]
    else:
        row_counts = {}
        row_errors = {}

    row_value = "À calculer"
    if row_counts and not row_errors:
        row_value = _format_number(sum(row_counts.values()))
    elif row_counts or row_errors:
        row_value = "Partiel"

    columns = st.columns(4)
    columns[0].metric("Tables disponibles", len(tables))
    columns[1].metric(
        "Colonnes",
        sum(len(table["columns"]) for table in tables),
    )
    columns[2].metric("Lignes", row_value)
    columns[3].metric("Mode", dataset_context.mode)

    if row_counts and not row_errors:
        st.caption(
            "Le total additionne les lignes de chaque table autorisée; "
            "une même entité peut apparaître dans plusieurs tables."
        )
    elif row_errors:
        st.caption("Certaines tables n’ont pas pu être comptées.")

    if metadata["missing_tables"]:
        st.warning(
            "Tables configurées mais absentes du schéma public : "
            + ", ".join(metadata["missing_tables"])
        )
    if not tables:
        st.info(
            "Aucune table autorisée n’est disponible. Vérifiez "
            "DB_ALLOWED_QUERY_TABLES et le schéma PostgreSQL public."
        )
        return

    st.subheader("Tables du dataset actif")
    catalog = pd.DataFrame(
        [
            {
                "Table": table["name"],
                "Colonnes": len(table["columns"]),
                "Description": table["description"],
            }
            for table in tables
        ]
    )
    st.dataframe(
        catalog,
        width="stretch",
        hide_index=True,
        alt="Tables autorisées dans le dataset PostgreSQL actif",
    )


def _render_dashboard() -> None:
    st.header("Vue d’ensemble")
    st.caption(
        f"{DATASET_MODE_LABELS[dataset_context.mode]} · "
        f"base PostgreSQL `{dataset_context.database_name}`"
    )
    if not _database_status()[0]:
        st.warning(
            "La base n’est pas joignable; les métadonnées du dataset "
            "ne peuvent pas être chargées."
        )
        return

    metadata = _load_active_schema()
    if metadata is not None:
        _render_dataset_overview(metadata)


def _render_data_workspace() -> None:
    st.header("Données")
    st.caption(
        f"Schéma autorisé de `{dataset_context.database_name}` "
        f"({DATASET_MODE_LABELS[dataset_context.mode]})"
    )

    database_available = _database_status()[0]
    metadata = None
    if database_available:
        metadata = _load_active_schema()
    else:
        st.warning(
            "La base PostgreSQL est indisponible. Le profilage CSV local "
            "reste utilisable indépendamment."
        )

    if metadata is not None:
        tables = metadata["tables"]
        if metadata["missing_tables"]:
            st.warning(
                "Tables configurées mais absentes du schéma public : "
                + ", ".join(metadata["missing_tables"])
            )
        if not tables:
            st.info(
                "Aucune table autorisée n’est disponible. Vérifiez "
                "DB_ALLOWED_QUERY_TABLES."
            )
        else:
            st.subheader("Catalogue du dataset actif")
            _render_dataset_overview(metadata)

            if st.button(
                "Calculer le nombre de lignes",
                key="count_dataset_rows",
            ):
                st.session_state.dataset_row_counts = _count_authorized_rows(
                    tables
                )
                st.rerun()

            selected_table = st.selectbox(
                "Table à prévisualiser",
                [table["name"] for table in tables],
                key="preview_table",
            )
            selected_metadata = next(
                table for table in tables if table["name"] == selected_table
            )
            if selected_metadata["columns"]:
                st.dataframe(
                    pd.DataFrame(selected_metadata["columns"]),
                    width="stretch",
                    hide_index=True,
                    alt=f"Colonnes de la table {selected_table}",
                )
            if selected_metadata["relationships"]:
                st.caption(
                    "Relations autorisées : "
                    + " · ".join(selected_metadata["relationships"])
                )

            if st.button(
                "Charger un aperçu de 10 lignes",
                key="load_table_preview",
            ):
                sql = (
                    "SELECT * FROM public."
                    f"{_quoted_table_name(selected_table)} LIMIT 10"
                )
                result = get_query_executor().execute(
                    sql,
                    dataset_context=dataset_context,
                )
                if not result.success:
                    st.error(
                        "L’aperçu n’a pas pu être chargé. "
                        "Vérifiez la disponibilité du dataset."
                    )
                elif result.data is None or result.data.empty:
                    st.info("Cette table ne contient aucune ligne.")
                else:
                    st.dataframe(
                        result.data,
                        width="stretch",
                        hide_index=True,
                        alt=f"Aperçu de la table {selected_table}",
                    )

    st.divider()
    st.subheader("Profiler un CSV local")
    st.info(
        "Ce profilage inspecte le fichier dans l’application Streamlit. "
        "Il ne l’ajoute pas à PostgreSQL et ne change pas le dataset actif."
    )
    file = st.file_uploader(
        "Choisir un fichier CSV",
        type=["csv"],
        key="csv_inspector",
        help="Le fichier sert uniquement à une inspection locale.",
    )

    if file:
        try:
            with st.spinner("Lecture du fichier CSV..."):
                data = pd.read_csv(file)
        except (
            UnicodeDecodeError,
            pd.errors.EmptyDataError,
            pd.errors.ParserError,
            ValueError,
            OSError,
        ):
            st.error("Le fichier CSV n’a pas pu être lu. Vérifiez son format.")
        else:
            st.caption(
                f"{file.name} · {_format_number(file.size)} octets"
            )
            metric_columns = st.columns(3)
            metric_columns[0].metric("Lignes", _format_number(len(data)))
            metric_columns[1].metric("Colonnes", data.shape[1])
            metric_columns[2].metric(
                "Doublons",
                _format_number(int(data.duplicated().sum())),
            )

            if data.empty:
                st.info("Le CSV contient des colonnes, mais aucune ligne.")
            st.subheader("Aperçu du fichier")
            st.dataframe(
                data.head(50),
                width="stretch",
                hide_index=True,
                alt="Aperçu des 50 premières lignes du CSV",
            )

            st.subheader("Types et valeurs manquantes")
            info = pd.DataFrame(
                {
                    "Type": data.dtypes.astype(str),
                    "Valeurs manquantes": data.isna().sum(),
                    "% manquantes": (data.isna().mean() * 100).round(2),
                }
            )
            st.dataframe(
                info,
                width="stretch",
                alt="Types de colonnes et valeurs manquantes du CSV",
            )


def _render_assistant() -> None:
    st.header("Assistant")
    st.caption(
        "Posez une question en langage naturel sur le dataset configuré."
    )

    if not st.session_state.conversation:
        examples_by_mode = {
            "arxiv": [
                "Combien de publications ont été mises à jour en 2020 ?",
                "Quels articles traitent des réseaux neuronaux ?",
                "Quelles sont les catégories les plus fréquentes ?",
            ],
            "olist": [
                "Combien de commandes ont été passées par mois ?",
                "Quels sont les 5 produits les plus vendus ?",
                "Quel est le délai moyen de livraison par état ?",
            ],
            "user": [],
        }
        examples = examples_by_mode[dataset_context.mode]
        if examples:
            st.caption("Questions suggérées")
            example_columns = st.columns(len(examples))
            selected_question = None
            for index, example in enumerate(examples):
                if example_columns[index].button(
                    example,
                    key=f"example_{index}",
                    width="stretch",
                ):
                    selected_question = example
                    break
        else:
            selected_question = None
            st.info(
                "Consultez les tables et colonnes dans l’espace Données, "
                "puis posez une question sur le schéma actif."
            )
    else:
        selected_question = None

    for index, message in enumerate(st.session_state.conversation):
        with st.chat_message(message["role"]):
            if message["role"] == "user":
                st.markdown(message["content"])
            elif "response" in message:
                _render_response(
                    message["response"],
                    message.get("chart_id", index),
                )
            else:
                st.markdown(message["content"])

    chat_question = st.chat_input("Posez votre question à DataSense...")
    if chat_question:
        selected_question = chat_question

    if selected_question and selected_question.strip():
        _append_question(selected_question.strip())


st.title("DataSense")
st.caption("Interrogez votre dataset avec le pipeline NL2SQL.")
_render_sidebar()

st.segmented_control(
    "Navigation",
    options=["Vue d’ensemble", "Assistant", "Données"],
    key="workspace_page",
    label_visibility="collapsed",
)

if st.session_state.workspace_page == "Assistant":
    _render_assistant()
elif st.session_state.workspace_page == "Données":
    _render_data_workspace()
else:
    _render_dashboard()

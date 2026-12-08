from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from backend.database.query_executor import QueryResult
from backend.services.nl2sql_service import NL2SQLResponse


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def _sql_response(data=None, success=True, status="success"):
    result = QueryResult(
        sql="SELECT category, total FROM report LIMIT 100",
        success=success,
        data=data,
        row_count=0 if data is None else len(data),
        column_names=[] if data is None else list(data.columns),
        execution_time_seconds=0.02,
        error_message=None if success else "database detail",
    )
    return NL2SQLResponse(
        question="Montre-moi les résultats.",
        status=status,
        sql="SELECT category, total FROM report LIMIT 100",
        is_valid_sql=True,
        execution_result=result,
        total_duration_seconds=0.12,
    )


def _load_app(
    monkeypatch,
    response=None,
    error=None,
    page="Assistant",
    database_name="datasense",
    allowed_tables=("arxiv_papers",),
):
    service = MagicMock()
    if error is not None:
        service.process_question.side_effect = error
    else:
        service.process_question.return_value = response

    monkeypatch.setattr(
        "backend.services.question_orchestrator.get_question_orchestrator",
        lambda: service,
    )
    monkeypatch.setattr("src.db.test_connection", lambda: ("PostgreSQL", True))
    monkeypatch.setattr(
        "backend.config.settings.get_settings",
        lambda: SimpleNamespace(
            db=SimpleNamespace(
                name=database_name,
                allowed_query_tables=allowed_tables,
            ),
            llm=SimpleNamespace(model="test-model"),
        ),
    )
    schema_tables = {
        table_name: SimpleNamespace(
            name=table_name,
            description="Table de test",
            columns={
                "id": SimpleNamespace(
                    type_name="integer",
                    nullable=False,
                    is_primary_key=True,
                    description="Identifiant",
                )
            },
            foreign_keys=[],
        )
        for table_name in allowed_tables
    }
    schema = SimpleNamespace(tables=schema_tables)
    monkeypatch.setattr(
        "backend.services.schema_linking.SchemaInspector.introspect",
        lambda self, force_refresh=False: schema,
    )
    readiness = SimpleNamespace(
        table_exists=True,
        has_embeddings=True,
        embedding_dimension=384,
    )
    semantic_service = MagicMock()
    semantic_service.readiness.return_value = readiness
    monkeypatch.setattr(
        "backend.services.semantic_search_service.get_semantic_search_service",
        lambda: semantic_service,
    )
    app = AppTest.from_file(str(APP_PATH))
    app.session_state["workspace_page"] = page
    app.run()
    return app, service


def test_app_loads_chat_input_and_examples_without_external_services(monkeypatch):
    app, service = _load_app(monkeypatch)

    assert not app.exception
    assert len(app.chat_input) == 1
    assert app.button(key="example_0").label.startswith("Combien")
    service.process_question.assert_not_called()


def test_dashboard_shows_metadata_for_the_configured_dataset(monkeypatch):
    app, service = _load_app(monkeypatch, page="Vue d’ensemble")

    assert not app.exception
    assert len(app.chat_input) == 0
    assert any(
        item.label == "Tables disponibles" and item.value == "1"
        for item in app.metric
    )
    assert any(
        item.label == "Colonnes" and item.value == "1"
        for item in app.metric
    )
    service.process_question.assert_not_called()


def test_olist_mode_shows_olist_examples_without_arxiv_health_status(
    monkeypatch,
):
    app, _ = _load_app(
        monkeypatch,
        page="Assistant",
        database_name="olist",
        allowed_tables=("orders",),
    )

    assert any("commandes" in button.label for button in app.button)
    assert not any(
        "papers_semantic" in item.value
        for item in app.warning
        if isinstance(item.value, str)
    )


def test_data_page_distinguishes_local_csv_profile_from_active_dataset(
    monkeypatch,
):
    app, _ = _load_app(monkeypatch, page="Données")

    assert not app.exception
    assert any(
        "ne l’ajoute pas à PostgreSQL" in item.value for item in app.info
    )
    assert any(
        item.label == "Choisir un fichier CSV" for item in app.file_uploader
    )


def test_row_count_uses_query_executor_with_active_dataset_context(monkeypatch):
    executor = MagicMock()
    executor.execute.return_value = QueryResult(
        sql='SELECT COUNT(*) AS row_count FROM public."arxiv_papers"',
        success=True,
        data=pd.DataFrame({"row_count": [42]}),
        row_count=1,
        column_names=["row_count"],
    )
    monkeypatch.setattr(
        "backend.database.query_executor.get_query_executor",
        lambda: executor,
    )
    app, _ = _load_app(monkeypatch, page="Données")

    app.button(key="count_dataset_rows").click().run()

    executor.execute.assert_called_once()
    sql, = executor.execute.call_args.args
    context = executor.execute.call_args.kwargs["dataset_context"]
    assert 'FROM public."arxiv_papers"' in sql
    assert context.database_name == "datasense"
    assert any(item.label == "Lignes" and item.value == "42" for item in app.metric)


def test_table_preview_uses_query_executor_with_active_dataset_context(
    monkeypatch,
):
    executor = MagicMock()
    executor.execute.return_value = QueryResult(
        sql='SELECT * FROM public."arxiv_papers" LIMIT 10',
        success=True,
        data=pd.DataFrame({"paper_id": [1]}),
        row_count=1,
        column_names=["paper_id"],
    )
    monkeypatch.setattr(
        "backend.database.query_executor.get_query_executor",
        lambda: executor,
    )
    app, _ = _load_app(monkeypatch, page="Données")

    app.button(key="load_table_preview").click().run()

    executor.execute.assert_called_once()
    sql, = executor.execute.call_args.args
    context = executor.execute.call_args.kwargs["dataset_context"]
    assert 'FROM public."arxiv_papers" LIMIT 10' in sql
    assert context.database_name == "datasense"
    assert len(app.dataframe) >= 1


def test_gemini_health_check_displays_the_model_that_succeeded(monkeypatch):
    llm_service = MagicMock()
    llm_service.test_connectivity.return_value = {
        "success": True,
        "model": "gemini-fallback",
    }
    monkeypatch.setattr(
        "backend.services.llm_service.get_llm_service",
        lambda: llm_service,
    )
    app, _ = _load_app(monkeypatch)

    next(
        button for button in app.button if button.label == "Tester Gemini"
    ).click().run()

    assert any("via gemini-fallback" in item.value for item in app.success)


def test_quick_example_submits_once_to_the_backend(monkeypatch):
    response = NL2SQLResponse(
        question="Combien de publications ont été mises à jour en 2020 ?",
        status="success",
        intent="sql",
        explanation="Résultat calculé.",
    )
    app, service = _load_app(monkeypatch, response=response)

    app.button(key="example_0").click().run()

    service.process_question.assert_called_once_with(
        "Combien de publications ont été mises à jour en 2020 ?",
        execute=True,
    )


def test_sql_question_renders_data_and_rerun_does_not_repeat_backend_call(
    monkeypatch,
):
    data = pd.DataFrame(
        {"category": ["A", "B"], "total": [3, 5]}
    )
    app, service = _load_app(monkeypatch, response=_sql_response(data))

    app.chat_input[0].set_value("Quels sont les totaux ?").run()

    service.process_question.assert_called_once_with(
        "Quels sont les totaux ?", execute=True
    )
    assert any("Quels sont les totaux ?" in item.value for item in app.markdown)
    assert len(app.dataframe) == 1

    app.run()

    service.process_question.assert_called_once()


def test_user_can_enable_a_relevant_bar_chart(monkeypatch):
    data = pd.DataFrame({"category": ["A", "B"], "total": [3, 5]})
    app, _ = _load_app(monkeypatch, response=_sql_response(data))

    app.chat_input[0].set_value("Compare les totaux.").run()
    app.selectbox(key="chart_type_1").set_value("Barres").run()

    assert len(app.get("vega_lite_chart")) == 1


def test_chart_is_not_suggested_for_high_cardinality_categories(monkeypatch):
    data = pd.DataFrame(
        {"arxiv_id": [f"paper-{index}" for index in range(31)], "total": range(31)}
    )
    app, _ = _load_app(monkeypatch, response=_sql_response(data))

    app.chat_input[0].set_value("Compare les commandes.").run()

    assert len(app.selectbox) == 0


def test_semantic_question_renders_answer_and_paper_evidence(monkeypatch):
    response = NL2SQLResponse(
        question="Que disent les résumés ?",
        status="success",
        intent="semantic",
        answer="Les clients mentionnent des retards.",
        semantic_results=[
            {
                "arxiv_id": "2401.00001",
                "title": "Efficient neural networks",
                "abstract": "Les réseaux neuronaux sont étudiés.",
                "similarity": 0.84,
            }
        ],
    )
    app, service = _load_app(monkeypatch, response=response)

    app.chat_input[0].set_value("Que disent les résumés ?").run()

    service.process_question.assert_called_once()
    assert any("Les clients mentionnent des retards." in item.value for item in app.markdown)
    assert any(item.label == "Articles pertinents" for item in app.expander)
    assert any("Les réseaux neuronaux sont étudiés." in item.value for item in app.text)


def test_mixed_question_renders_sql_table_and_semantic_evidence(monkeypatch):
    sql_response = _sql_response(pd.DataFrame({"category": ["A"], "total": [3]}))
    sql_response.intent = "mixed"
    sql_response.answer = "Les avis associés évoquent la livraison."
    sql_response.semantic_results = [
        {
            "arxiv_id": "2401.00001",
            "title": "Efficient neural networks",
            "abstract": "Les résumés discutent des réseaux neuronaux.",
            "similarity": 0.92,
        }
    ]
    app, service = _load_app(monkeypatch, response=sql_response)

    app.chat_input[0].set_value("Quel sujet et que disent les résumés ?").run()

    service.process_question.assert_called_once()
    assert len(app.dataframe) == 1
    assert any(
        "Les avis associés évoquent la livraison." in item.value
        for item in app.markdown
    )
    assert any("Les résumés discutent des réseaux neuronaux." in item.value for item in app.text)


def test_new_conversation_clears_session_history(monkeypatch):
    response = NL2SQLResponse(
        question="Total ?",
        status="success",
        intent="sql",
        explanation="Résultat calculé.",
    )
    app, service = _load_app(monkeypatch, response=response)
    app.chat_input[0].set_value("Total ?").run()
    assert len(app.session_state["conversation"]) == 2
    service.process_question.assert_called_once()

    app.button(key="new_conversation").click().run()

    assert app.session_state["conversation"] == []
    service.process_question.assert_called_once()


def test_backend_exception_is_shown_without_internal_details(monkeypatch):
    app, service = _load_app(
        monkeypatch,
        error=RuntimeError("secret connection detail"),
    )

    app.chat_input[0].set_value("Question indisponible").run()

    service.process_question.assert_called_once()
    assert any("temporairement indisponible" in item.value for item in app.error)
    assert all("secret connection detail" not in item.value for item in app.error)


def test_empty_sql_results_show_an_informative_message(monkeypatch):
    response = _sql_response(pd.DataFrame(), success=True)
    app, _ = _load_app(monkeypatch, response=response)

    app.chat_input[0].set_value("Résultats vides ?").run()

    assert any("aucun enregistrement" in item.value for item in app.info)


def test_sql_execution_error_does_not_expose_database_error(monkeypatch):
    response = _sql_response(success=False, status="execution_error")
    app, _ = _load_app(monkeypatch, response=response)

    app.chat_input[0].set_value("Échec SQL ?").run()

    assert any("Les résultats SQL ne sont pas disponibles." in item.value for item in app.warning)
    assert all("database detail" not in item.value for item in app.warning)


def test_gemini_failure_is_presented_without_provider_details(monkeypatch):
    response = NL2SQLResponse(
        question="Question",
        status="error",
        intent="semantic",
        error_code="GEMINI_PROVIDER_UNAVAILABLE",
        provider_status=503,
        error_message="private API response",
    )
    app, _ = _load_app(monkeypatch, response=response)

    app.chat_input[0].set_value("Question").run()

    assert any("HTTP 503" in item.value for item in app.error)
    assert all("private API response" not in item.value for item in app.error)


def test_semantic_search_failure_has_actionable_safe_message(monkeypatch):
    response = NL2SQLResponse(
        question="Que disent les avis ?",
        status="error",
        intent="semantic",
        error_code="SEMANTIC_TABLE_MISSING",
        error_message="private relation detail",
    )
    app, _ = _load_app(monkeypatch, response=response)

    app.chat_input[0].set_value("Que disent les avis ?").run()

    assert any("public.papers_semantic" in item.value for item in app.error)
    assert all("private relation detail" not in item.value for item in app.error)


@pytest.mark.parametrize(
    ("status", "message"),
    [
        ("clarification_required", "Merci de préciser votre question."),
        ("security_rejected", "contrôle de sécurité SQL"),
        ("unsupported", "Cette question ne peut pas être traitée."),
        ("error", "Le traitement a échoué."),
    ],
)
def test_backend_statuses_have_user_facing_messages(monkeypatch, status, message):
    response = NL2SQLResponse(
        question="Question",
        status=status,
        explanation="",
        error_message="secret detail",
        error_code="UNKNOWN",
    )
    app, _ = _load_app(monkeypatch, response=response)

    app.chat_input[0].set_value("Question").run()

    displayed = [
        item.value
        for collection in (app.warning, app.error, app.info)
        for item in collection
    ]
    assert any(message in value for value in displayed)
    assert all("secret detail" not in value for value in displayed)

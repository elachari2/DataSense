"""End-to-end validation of the 7 core analytical & security scenarios (Section 14)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

import pandas as pd

from backend.config.settings import LLMSettings, Settings
from backend.database.query_executor import QueryResult
from backend.services.analysis_service import AnalysisService
from backend.services.dataset_understanding import build_dataset_profile
from backend.services.nl2sql_service import NL2SQLResponse


@dataclass
class _StubLLMResponse:
    text: str
    success: bool = True
    error_code: Optional[str] = None
    provider_status: Optional[int] = None
    duration_seconds: float = 0.05


class _StubLLM:
    is_local = True
    provider_name = "ollama"
    model = "qwen2.5:3b-instruct"

    def __init__(self, answer_text: str):
        self.answer_text = answer_text
        self.calls: list[dict[str, Any]] = []

    def generate(self, prompt: str, **kwargs) -> _StubLLMResponse:
        self.calls.append({"prompt": prompt, **kwargs})
        return _StubLLMResponse(text=f'{{"answer": "{self.answer_text}"}}')


def _sales_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_date": ["2024-03-01", "2024-07-10", "2025-02-12", "2025-05-18"],
            "product_name": ["Casque Pro", "Clavier", "Casque Pro", "Écran"],
            "category": ["Audio", "Périphériques", "Audio", "Affichage"],
            "revenue": [500.0, 200.0, 750.0, 400.0],
            "customer_review": [
                "Son exceptionnel, je recommande.",
                "Livraison rapide et emballage soigné.",
                "Batterie défaillante et délai très long, très déçu.",
                "Excellente qualité d'image.",
            ],
        }
    )


def test_scenario_1_numerical_revenue_and_kpi(monkeypatch):
    df = _sales_df()
    ds_id = "1" * 32
    ds_meta = {
        "dataset_id": ds_id,
        "original_filename": "sales.csv",
        "display_name": "Ventes",
        "table_name": f"dataset_{ds_id}",
        "row_count": len(df),
        "column_count": len(df.columns),
        "is_active": True,
    }
    profile = build_dataset_profile(df, "Ventes")

    monkeypatch.setattr("backend.services.analysis_service.get_dataset", lambda _id: ds_meta)
    monkeypatch.setattr("backend.services.analysis_service.get_or_build_profile", lambda _ds: profile)
    monkeypatch.setattr(
        "backend.services.analysis_service.resolve_mode_config",
        lambda *a, **kw: type(
            "R", (), {"settings": Settings(), "dataset_context": None}
        )(),
    )
    monkeypatch.setattr(
        "backend.services.nl2sql_service.NL2SQLService.process_question",
        lambda self, q, **kw: NL2SQLResponse(
            question=q,
            status="success",
            sql="SELECT SUM(revenue) AS total_revenue FROM user_datasets.dataset_1 LIMIT 100",
            is_valid_sql=True,
            execution_result=QueryResult(
                sql="SELECT 1",
                success=True,
                data=pd.DataFrame({"total_revenue": [1850.0]}),
                row_count=1,
                column_names=["total_revenue"],
            ),
        ),
    )

    service = AnalysisService(llm_service=_StubLLM("Votre chiffre d'affaires total est de 1 850 EUR."))
    res = service.analyze("How much revenue did I generate?", dataset_id=ds_id)

    assert res["status"] == "success"
    assert res["analysis_type"] == "structured"
    assert res["verified_numbers"]["rows"][0]["total_revenue"] == 1850.0
    assert res["visualization"]["type"] == "kpi"
    assert res["sql"] is None  # Hidden from non-technical users


def test_scenario_2_comparison_returns_bar_chart_and_table(monkeypatch):
    df = _sales_df()
    ds_id = "2" * 32
    ds_meta = {
        "dataset_id": ds_id,
        "original_filename": "sales.csv",
        "table_name": f"dataset_{ds_id}",
        "is_active": True,
    }
    profile = build_dataset_profile(df, "Ventes")

    monkeypatch.setattr("backend.services.analysis_service.get_dataset", lambda _id: ds_meta)
    monkeypatch.setattr("backend.services.analysis_service.get_or_build_profile", lambda _ds: profile)
    monkeypatch.setattr(
        "backend.services.analysis_service.resolve_mode_config",
        lambda *a, **kw: type("R", (), {"settings": Settings(), "dataset_context": None})(),
    )
    monkeypatch.setattr(
        "backend.services.nl2sql_service.NL2SQLService.process_question",
        lambda self, q, **kw: NL2SQLResponse(
            question=q,
            status="success",
            sql="SELECT category, SUM(revenue) AS revenue FROM user_datasets.dataset_2 GROUP BY category LIMIT 100",
            is_valid_sql=True,
            execution_result=QueryResult(
                sql="SELECT 1",
                success=True,
                data=pd.DataFrame(
                    {
                        "category": ["Audio", "Affichage", "Périphériques"],
                        "revenue": [1250.0, 400.0, 200.0],
                    }
                ),
                row_count=3,
                column_names=["category", "revenue"],
            ),
        ),
    )

    service = AnalysisService(llm_service=_StubLLM("La catégorie Audio génère le plus de ventes."))
    res = service.analyze("Compare revenue by product category.", dataset_id=ds_id)

    assert res["status"] == "success"
    assert res["verified_numbers"]["row_count"] == 3
    assert res["visualization"]["type"] == "bar"
    assert res["visualization"]["x_column"] == "category"


def test_scenario_3_semantic_dissatisfaction_has_no_artificial_chart(monkeypatch):
    df = _sales_df()
    ds_id = "3" * 32
    ds_meta = {
        "dataset_id": ds_id,
        "original_filename": "sales.csv",
        "table_name": f"dataset_{ds_id}",
        "is_active": True,
    }
    profile = build_dataset_profile(df, "Ventes")

    monkeypatch.setattr("backend.services.analysis_service.get_dataset", lambda _id: ds_meta)
    monkeypatch.setattr("backend.services.analysis_service.get_or_build_profile", lambda _ds: profile)
    monkeypatch.setattr("backend.services.analysis_service.has_dataset_text_index", lambda _id: True)
    monkeypatch.setattr(
        "backend.services.analysis_service.search_dataset_text",
        lambda _id, q, **kw: [
            {
                "row_index": 2,
                "column_name": "customer_review",
                "entity_column": "product_name",
                "entity_key": "Casque Pro",
                "content": "Batterie défaillante et délai très long, très déçu.",
                "similarity": 0.91,
            }
        ],
    )

    service = AnalysisService(llm_service=_StubLLM("Un commentaire signale une batterie défaillante sur Casque Pro."))
    res = service.analyze("Find customer comments expressing dissatisfaction.", dataset_id=ds_id)

    assert res["status"] == "success"
    assert res["analysis_type"] == "semantic"
    assert len(res["textual_evidence"]) == 1
    assert "Batterie défaillante" in res["textual_evidence"][0]["excerpt"]
    assert res["visualization"]["type"] == "none"


def test_scenario_4_hybrid_links_revenue_and_negative_reviews(monkeypatch):
    df = _sales_df()
    ds_id = "4" * 32
    ds_meta = {
        "dataset_id": ds_id,
        "original_filename": "sales.csv",
        "table_name": f"dataset_{ds_id}",
        "is_active": True,
    }
    profile = build_dataset_profile(df, "Ventes")

    monkeypatch.setattr("backend.services.analysis_service.get_dataset", lambda _id: ds_meta)
    monkeypatch.setattr("backend.services.analysis_service.get_or_build_profile", lambda _ds: profile)
    monkeypatch.setattr("backend.services.analysis_service.has_dataset_text_index", lambda _id: True)
    monkeypatch.setattr(
        "backend.services.analysis_service.search_dataset_text",
        lambda _id, q, **kw: [
            {
                "row_index": 2,
                "column_name": "customer_review",
                "entity_column": "product_name",
                "entity_key": "Casque Pro",
                "content": "Batterie défaillante et délai très long, très déçu.",
                "similarity": 0.89,
            }
        ],
    )

    class _FakeMappings:
        def __init__(self, rows):
            self._rows = rows

        def all(self):
            return self._rows

    class _FakeResult:
        def __init__(self, rows):
            self._rows = rows

        def mappings(self):
            return _FakeMappings(self._rows)

    class _FakeConn:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def begin(self):
            return None

        def rollback(self):
            return None

        def execute(self, stmt, params=None):
            if "SET TRANSACTION READ ONLY" in str(stmt):
                return _FakeResult([])
            return _FakeResult([{"entite": "Casque Pro", "total_mesure": 1250.0, "nb_enregistrements": 2}])

    class _FakeEngine:
        def connect(self):
            return _FakeConn()

    monkeypatch.setattr("backend.services.analysis_service.get_engine", lambda: _FakeEngine())

    service = AnalysisService(llm_service=_StubLLM("Casque Pro cumule 1 250 EUR de ventes et un avis négatif."))
    res = service.analyze("Which products have the highest revenue and negative reviews?", dataset_id=ds_id)

    assert res["status"] == "success"
    assert res["analysis_type"] == "hybrid"
    assert res["verified_numbers"]["rows"][0]["product_name"] == "Casque Pro"
    assert len(res["textual_evidence"]) == 1
    assert res["interpretation"] is not None
    assert res["visualization"]["type"] == "kpi"


def test_scenario_5_ambiguous_amount_asks_clarification(monkeypatch):
    df = pd.DataFrame(
        {
            "invoice_amount": [100.0, 200.0],
            "payment": [90.0, 200.0],
        }
    )
    ds_id = "5" * 32
    ds_meta = {"dataset_id": ds_id, "original_filename": "bills.csv", "table_name": f"dataset_{ds_id}"}
    profile = build_dataset_profile(df, "Factures")

    monkeypatch.setattr("backend.services.analysis_service.get_dataset", lambda _id: ds_meta)
    monkeypatch.setattr("backend.services.analysis_service.get_or_build_profile", lambda _ds: profile)

    service = AnalysisService(llm_service=_StubLLM("ok"))
    res = service.analyze("What is the total amount?", dataset_id=ds_id)

    assert res["status"] == "clarification_required"
    assert len(res["clarification_options"]) >= 2


def test_scenario_6_followup_receives_conversation_history(monkeypatch):
    df = _sales_df()
    ds_id = "6" * 32
    conv_id = "c" * 32
    ds_meta = {"dataset_id": ds_id, "original_filename": "sales.csv", "table_name": f"dataset_{ds_id}"}
    profile = build_dataset_profile(df, "Ventes")

    captured: dict[str, Any] = {}
    monkeypatch.setattr("backend.services.analysis_service.get_dataset", lambda _id: ds_meta)
    monkeypatch.setattr("backend.services.analysis_service.get_or_build_profile", lambda _ds: profile)
    monkeypatch.setattr(
        "backend.services.analysis_service.get_recent_history",
        lambda _cid, limit=6: [
            {
                "role": "user",
                "content": "Which product generated the most revenue?",
                "payload": {},
            },
            {
                "role": "assistant",
                "content": "Casque Pro génère le plus de chiffre d'affaires.",
                "payload": {"internal_metric_hint": "product_name, total_revenue"},
            },
        ],
    )
    monkeypatch.setattr(
        "backend.services.analysis_service.resolve_mode_config",
        lambda *a, **kw: type("R", (), {"settings": Settings(), "dataset_context": None})(),
    )

    def _capture_nl2sql(self, q, **kw):
        captured["extra_context"] = kw.get("extra_context")
        captured["allow_single_table_fallback"] = kw.get("allow_single_table_fallback")
        return NL2SQLResponse(
            question=q,
            status="success",
            sql="SELECT product_name, SUM(revenue) AS total_revenue FROM user_datasets.dataset_6 GROUP BY product_name LIMIT 100",
            is_valid_sql=True,
            execution_result=QueryResult(
                sql="SELECT 1",
                success=True,
                data=pd.DataFrame({"product_name": ["Casque Pro"], "total_revenue": [500.0]}),
                row_count=1,
                column_names=["product_name", "total_revenue"],
            ),
        )

    monkeypatch.setattr("backend.services.nl2sql_service.NL2SQLService.process_question", _capture_nl2sql)

    service = AnalysisService(llm_service=_StubLLM("En 2024, Casque Pro était également en tête avec 500 EUR."))
    res = service.analyze("And what about last year?", dataset_id=ds_id, conversation_id=conv_id)

    assert res["status"] == "success"
    assert captured["allow_single_table_fallback"] is True
    assert "Which product generated the most revenue?" in (captured["extra_context"] or "")
    assert "2025" in (captured["extra_context"] or "")  # Temporal reference injected


def test_scenario_7_destructive_sql_rejected_without_touching_db():
    service = AnalysisService(llm_service=_StubLLM("ignored"))
    res = service.analyze("DROP TABLE orders; DELETE FROM arxiv_papers;")

    assert res["status"] == "rejected"
    assert res["analysis_type"] == "security"
    assert "lecture seule" in res["answer"].lower()


def test_freeform_semantic_and_llm_routing_fallback(monkeypatch):
    df = _sales_df()
    profile = build_dataset_profile(df, "Ventes")

    # 1. Free-form semantic phrasing from specification
    service = AnalysisService(llm_service=_StubLLM("ok"))
    assert (
        service._route_intent(
            "Identify documents discussing artificial intelligence.",
            mode="arxiv",
            profile=None,
            dataset_meta=None,
            history=[],
        )
        == "semantic"
    )
    assert (
        service._route_intent(
            "Summarize the main concerns expressed in customer reviews.",
            mode="user",
            profile=profile,
            dataset_meta=None,
            history=[],
        )
        == "semantic"
    )

    # 2. Ambiguous phrasing with no regex keywords triggers LLM fallback route
    class _RouteLLM:
        is_local = True
        provider_name = "ollama"
        model = "qwen"

        def generate(self, prompt: str, **kwargs):
            return _StubLLMResponse(text='{"route": "semantic"}')

    route_service = AnalysisService(llm_service=_RouteLLM())
    assert (
        route_service._route_intent(
            "What are people unhappy about here?",
            mode="user",
            profile=profile,
            dataset_meta=None,
            history=[],
        )
        == "semantic"
    )


def test_multitable_olist_followup_contextualizes_question(monkeypatch):
    captured: dict[str, Any] = {}
    conv_id = "d" * 32

    monkeypatch.setattr(
        "backend.services.analysis_service.get_recent_history",
        lambda _cid, limit=6: [
            {
                "role": "user",
                "content": "Which products generated the highest sales?",
                "payload": {},
            },
            {
                "role": "assistant",
                "content": "Top products listed.",
                "payload": {"internal_metric_hint": "product_id, price"},
            },
        ],
    )
    monkeypatch.setattr(
        "backend.services.analysis_service.resolve_mode_config",
        lambda *a, **kw: type("R", (), {"settings": Settings(), "dataset_context": None})(),
    )

    def _capture(self, q, **kw):
        captured["sql_question"] = q
        return NL2SQLResponse(
            question=q,
            status="success",
            sql="SELECT product_id, SUM(price) AS total FROM public.order_items GROUP BY product_id LIMIT 100",
            is_valid_sql=True,
            execution_result=QueryResult(
                sql="SELECT 1",
                success=True,
                data=pd.DataFrame({"product_id": ["P1"], "total": [300.0]}),
                row_count=1,
                column_names=["product_id", "total"],
            ),
        )

    monkeypatch.setattr("backend.services.nl2sql_service.NL2SQLService.process_question", _capture)
    service = AnalysisService(llm_service=_StubLLM("Voici les résultats pour l'année précédente."))
    res = service.analyze("And what about last year?", demo_mode="olist", conversation_id=conv_id)

    assert res["status"] == "success"
    assert "Which products generated the highest sales?" in captured["sql_question"]
    assert "And what about last year?" in captured["sql_question"]


def test_arxiv_hybrid_combines_yearly_counts_and_semantic_papers(monkeypatch):
    class _FakeSem:
        def search(self, query: str, top_k: int = 20):
            return [
                {
                    "arxiv_id": "2001.00001",
                    "title": "Transformers in 2020",
                    "abstract": "Deep learning transformer paper.",
                    "similarity": 0.91,
                    "update_date": "2020-05-01",
                    "categories": "cs.LG",
                    "arxiv_url": "https://arxiv.org/abs/2001.00001",
                },
                {
                    "arxiv_id": "2021.00002",
                    "title": "Attention Scaling",
                    "abstract": "Scaling laws.",
                    "similarity": 0.87,
                    "update_date": "2021-06-01",
                    "categories": "cs.CL",
                    "arxiv_url": "https://arxiv.org/abs/2021.00002",
                },
            ]

    class _FakeMappings:
        def all(self):
            return [
                {"annee": 2020, "publications": 1},
                {"annee": 2021, "publications": 1},
            ]

    class _FakeResult:
        def mappings(self):
            return _FakeMappings()

    class _FakeConn:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def begin(self):
            return None

        def rollback(self):
            return None

        def execute(self, stmt, params=None):
            return _FakeResult()

    class _FakeEngine:
        def connect(self):
            return _FakeConn()

    monkeypatch.setattr("backend.services.analysis_service.get_semantic_search_service", lambda: _FakeSem())
    monkeypatch.setattr("backend.services.analysis_service.get_engine", lambda: _FakeEngine())

    service = AnalysisService(llm_service=_StubLLM("Les articles sur les transformers augmentent entre 2020 et 2021."))
    res = service.analyze("Compare count of papers discussing transformers by year", demo_mode="arxiv")

    assert res["status"] == "success"
    assert res["analysis_type"] == "hybrid"
    assert res["verified_numbers"]["row_count"] == 2
    assert len(res["textual_evidence"]) == 2
    assert res["interpretation"] is not None
    assert res["visualization"]["type"] == "line"


def test_catalog_dataset_never_picks_period_year_as_primary_measure():
    df = pd.DataFrame(
        {
            "show_id": ["s1", "s2", "s3"],
            "type": ["Movie", "TV Show", "Movie"],
            "title": ["Automata", "Dark", "The Matrix"],
            "release_year": [2014, 2017, 1999],
            "description": [
                "In a dystopian future, robots evolve beyond human protocol.",
                "A missing child sets four families on a hunt for answers across time.",
                "A computer hacker learns reality is a simulation created by machines.",
            ],
        }
    )
    profile = build_dataset_profile(df, "Netflix Sample")
    service = AnalysisService(llm_service=_StubLLM("ok"))
    assert service._pick_primary_measure(profile) is None


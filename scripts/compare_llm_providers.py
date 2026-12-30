"""Benchmark script comparing remote (Gemini) and local (Ollama) LLM providers.

Runs the exact same NL2SQL analytical prompts across configured providers on a
sample schema, measuring latency, JSON compliance, and read-only SQL validity
(via SQLValidator). Gracefully skips any provider that is not configured or
unreachable locally.
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from backend.config.settings import get_settings
from backend.security.sql_validator import SQLValidator
from backend.services.llm_provider import OllamaLLMService
from backend.services.llm_service import GeminiLLMService

BENCHMARK_PROMPTS: list[dict[str, str]] = [
    {
        "id": "count_fr",
        "question": "Combien de lignes contient ce jeu de données ?",
    },
    {
        "id": "revenue_en",
        "question": "What is the total revenue generated across all sales?",
    },
    {
        "id": "group_fr",
        "question": "Compare le chiffre d'affaires par catégorie de produits.",
    },
    {
        "id": "top_en",
        "question": "Which top 5 products generated the highest sales?",
    },
    {
        "id": "trend_fr",
        "question": "Comment le chiffre d'affaires a-t-il évolué par mois ?",
    },
    {
        "id": "ambiguous_en",
        "question": "What is the total amount?",
    },
]

SAMPLE_SCHEMA_DDL = """TABLE user_datasets.dataset_demo:
  - order_id: TEXT
  - order_date: TIMESTAMP
  - product_name: TEXT
  - category: TEXT
  - quantity: BIGINT
  - revenue: DOUBLE PRECISION
  - customer_review: TEXT"""

SYSTEM_INSTRUCTION = """You are a PostgreSQL analyst. Return ONLY a JSON object:
{"status": "success" | "clarification_required" | "unsupported", "sql": string | null, "explanation": string}.
Use table user_datasets.dataset_demo. Read-only SELECT only."""


def evaluate_provider(name: str, provider: Any) -> dict[str, Any]:
    validator = SQLValidator(default_limit=100, max_limit=500)
    results: list[dict[str, Any]] = []

    for item in BENCHMARK_PROMPTS:
        started = time.perf_counter()
        prompt = f"SCHEMA:\n{SAMPLE_SCHEMA_DDL}\n\nQUESTION: {item['question']}"
        res = provider.generate(
            prompt=prompt,
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.0,
            response_mime_type="application/json",
        )
        elapsed = round(time.perf_counter() - started, 3)

        valid_json = False
        valid_sql = False
        status = "error"
        if res.success and res.text:
            try:
                parsed = json.loads(res.text)
                valid_json = isinstance(parsed, dict)
                status = str(parsed.get("status", "unknown"))
                sql = parsed.get("sql")
                if status == "success" and isinstance(sql, str):
                    check = validator.validate(
                        sql,
                        allowed_tables={"dataset_demo"},
                        allowed_schemas={"user_datasets"},
                    )
                    valid_sql = check.valid
            except Exception:
                pass

        results.append(
            {
                "id": item["id"],
                "latency_s": elapsed,
                "success": res.success,
                "valid_json": valid_json,
                "valid_sql": valid_sql,
                "status": status,
                "error_code": res.error_code,
            }
        )

    latencies = [r["latency_s"] for r in results]
    return {
        "provider": name,
        "model": getattr(provider, "model", "unknown"),
        "local": bool(getattr(provider, "is_local", False)),
        "total_prompts": len(results),
        "valid_json_count": sum(1 for r in results if r["valid_json"]),
        "valid_sql_count": sum(1 for r in results if r["valid_sql"]),
        "avg_latency_s": round(sum(latencies) / max(1, len(latencies)), 3),
        "details": results,
    }


def main() -> int:
    settings = get_settings()
    report: dict[str, Any] = {"providers": []}

    # 1. Check Gemini
    if settings.llm.api_key and not settings.llm.local_only:
        gemini_settings = replace(
            settings, llm=replace(settings.llm, provider="gemini", local_only=False)
        )
        gemini = GeminiLLMService(settings=gemini_settings)
        report["providers"].append(evaluate_provider("gemini", gemini))
    else:
        report["providers"].append(
            {
                "provider": "gemini",
                "skipped": True,
                "reason": "Clé API absente ou mode LOCAL_ONLY activé.",
            }
        )

    # 2. Check Ollama (Qwen / Llama)
    for model_name in (settings.llm.ollama_model, "llama3.2:3b"):
        ollama_settings = replace(
            settings,
            llm=replace(settings.llm, provider="ollama", ollama_model=model_name),
        )
        ollama = OllamaLLMService(settings=ollama_settings)
        conn = ollama.test_connectivity()
        if conn["success"]:
            report["providers"].append(evaluate_provider(f"ollama:{model_name}", ollama))
        else:
            report["providers"].append(
                {
                    "provider": f"ollama:{model_name}",
                    "skipped": True,
                    "reason": conn.get("error_code") or "Ollama non disponible localement",
                    "available_models": conn.get("available_models", []),
                }
            )

    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

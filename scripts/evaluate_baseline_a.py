"""
DataSense - Baseline A Automated Evaluation Script.
Evaluates the NL2SQL pipeline against the 30 reference questions benchmark:
Generates SQL via Gemini, executes both generated and reference SQL against PostgreSQL,
compares results, measures response times, and outputs reports/baseline_a_results.json.
"""

import argparse
import os
import re
import statistics
import sys
import json
import time
from collections import Counter
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from decimal import Decimal
from typing import Optional, List, Dict, Any
import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.config.settings import get_settings
from backend.services.nl2sql_service import get_nl2sql_service
from backend.database.query_executor import get_query_executor


def are_results_equivalent(df_gen: Optional[pd.DataFrame], df_ref: Optional[pd.DataFrame]) -> bool:
    """
    Compares two DataFrames for semantic/numerical equivalence:
    - Handles scalar single-value answers (e.g. COUNT, SUM, AVG) regardless of column name aliases.
    - Handles multiple rows and columns with tolerance for float rounding and ordering.
    """
    if df_gen is None or df_ref is None:
        return False
    if df_gen.empty and df_ref.empty:
        return True
    if df_gen.empty != df_ref.empty:
        return False

    # 1. Single scalar value comparison (most common for aggregation)
    if df_gen.shape == (1, 1) and df_ref.shape == (1, 1):
        v_gen = df_gen.iloc[0, 0]
        v_ref = df_ref.iloc[0, 0]
        if v_gen is None and v_ref is None:
            return True
        try:
            f_gen = float(v_gen)
            f_ref = float(v_ref)
            return abs(f_gen - f_ref) < 0.05
        except (ValueError, TypeError):
            return str(v_gen).strip().lower() == str(v_ref).strip().lower()

    # 2. Same number of rows and columns
    if df_gen.shape != df_ref.shape:
        return False

    # 3. Value-based comparison across rows
    # Convert Decimals to float
    def normalize_val(val):
        if isinstance(val, (Decimal, np.floating)):
            return round(float(val), 2)
        if isinstance(val, (int, np.integer)):
            return int(val)
        return str(val).strip().lower()

    # Compare set of rows or sorted rows
    try:
        norm_gen = [tuple(normalize_val(x) for x in row) for row in df_gen.values]
        norm_ref = [tuple(normalize_val(x) for x in row) for row in df_ref.values]
        return sorted(norm_gen, key=str) == sorted(norm_ref, key=str)
    except Exception:
        return False


def run_evaluation(limit: Optional[int] = None, delay_between_requests: float = 4.0):
    settings = get_settings()
    nl2sql_service = get_nl2sql_service()
    query_executor = get_query_executor()

    questions_path = BASE_DIR / "data" / "evaluation" / "questions.json"
    if not questions_path.exists():
        raise FileNotFoundError(f"Reference questions not found at {questions_path}")

    with open(questions_path, "r", encoding="utf-8") as f:
        questions = json.load(f)

    if limit:
        questions = questions[:limit]

    total_questions = len(questions)
    print("=" * 75)
    print("DATASENSE — BASELINE A AUTOMATED EVALUATION")
    print(f"Provider: {settings.llm.provider.upper()} | Model: {settings.llm.model}")
    print(f"Evaluating {total_questions} reference benchmark questions against PostgreSQL...")
    print(f"Rate limiting delay: {delay_between_requests}s per question (to stay under Free Tier 15 RPM)")
    print("=" * 75)

    results = []
    successful_generations = 0
    successful_executions = 0
    correct_results = 0
    total_time = 0.0

    for idx, item in enumerate(questions, 1):
        q_id = item["id"]
        q_text = item["question"]
        ref_sql = item["reference_sql"]
        cat = item.get("category", "general")
        diff = item.get("difficulty", "medium")

        print(f"\n[{idx}/{total_questions}] (ID {q_id}) {q_text}")

        # 1. Execute ground truth reference query
        ref_exec = query_executor.execute(ref_sql)
        df_ref = ref_exec.data if ref_exec.success else None

        # 2. Generate and execute SQL via NL2SQL service
        q_start = time.time()
        nl_resp = nl2sql_service.process_question(q_text, execute=True)
        q_duration = time.time() - q_start
        total_time += q_duration

        gen_sql = nl_resp.sql
        is_gen_ok = nl_resp.status == "success" and gen_sql is not None
        is_exec_ok = is_gen_ok and nl_resp.execution_result is not None and nl_resp.execution_result.success
        df_gen = nl_resp.data if is_exec_ok else None

        # 3. Check result equivalence
        is_accurate = False
        if is_exec_ok and df_ref is not None:
            is_accurate = are_results_equivalent(df_gen, df_ref)

        if is_gen_ok:
            successful_generations += 1
        if is_exec_ok:
            successful_executions += 1
        if is_accurate:
            correct_results += 1

        status_flag = "CORRECT" if is_accurate else ("EXEC_OK (DIFF)" if is_exec_ok else ("GEN_OK (EXEC_FAIL)" if is_gen_ok else "FAIL"))
        print(f"   Status: {status_flag} | Time: {q_duration:.2f}s")
        if gen_sql:
            print(f"   Generated SQL: {gen_sql}")
        if not is_exec_ok and nl_resp.error_message:
            print(f"   Error: {nl_resp.error_message}")

        results.append({
            "id": q_id,
            "question": q_text,
            "category": cat,
            "difficulty": diff,
            "language": item.get("language", "en"),
            "reference_sql": ref_sql,
            "generated_sql": gen_sql,
            "generation_success": is_gen_ok,
            "execution_success": is_exec_ok,
            "execution_accuracy": is_accurate,
            "duration_seconds": round(q_duration, 3),
            "llm_duration_seconds": round(nl_resp.llm_duration_seconds, 3),
            "explanation": nl_resp.explanation,
            "error_message": nl_resp.error_message
        })

        if delay_between_requests > 0 and idx < total_questions:
            time.sleep(delay_between_requests)

    # Metrics calculation
    gen_rate = (successful_generations / total_questions) * 100 if total_questions > 0 else 0.0
    exec_rate = (successful_executions / successful_generations) * 100 if successful_generations > 0 else 0.0
    accuracy_rate = (correct_results / total_questions) * 100 if total_questions > 0 else 0.0
    error_rate = ((total_questions - correct_results) / total_questions) * 100 if total_questions > 0 else 0.0
    avg_response_time = (total_time / total_questions) if total_questions > 0 else 0.0

    report = {
        "evaluation_timestamp": datetime.now().isoformat(),
        "provider": settings.llm.provider,
        "model": settings.llm.model,
        "database": settings.db.name,
        "total_questions": total_questions,
        "successful_generations": successful_generations,
        "successful_executions": successful_executions,
        "correct_results": correct_results,
        "failed_questions": total_questions - correct_results,
        "metrics": {
            "sql_generation_success_rate_percent": round(gen_rate, 2),
            "sql_execution_success_rate_percent": round(exec_rate, 2),
            "execution_accuracy_percent": round(accuracy_rate, 2),
            "error_rate_percent": round(error_rate, 2),
            "average_response_time_seconds": round(avg_response_time, 3)
        },
        "questions": results
    }

    report_dir = BASE_DIR / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / "baseline_a_results.json"

    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print("\n" + "=" * 75)
    print("EVALUATION SUMMARY")
    print("=" * 75)
    print(f"Total Questions Evaluated       : {total_questions}")
    print(f"SQL Generation Success Rate    : {gen_rate:.1f}% ({successful_generations}/{total_questions})")
    print(f"SQL Execution Success Rate     : {exec_rate:.1f}% ({successful_executions}/{successful_generations})")
    print(f"Execution Accuracy (Equivalence): {accuracy_rate:.1f}% ({correct_results}/{total_questions})")
    print(f"Error Rate                     : {error_rate:.1f}%")
    print(f"Average Response Time          : {avg_response_time:.2f}s")
    print(f"Report saved to                : {report_path}")
    print("=" * 75)

    return report


def _normalize_expected_value(value):
    if value is None or pd.isna(value):
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (Decimal, float, int, np.number)) and not isinstance(value, bool):
        return round(float(value), 2)
    return value


def results_match_expected(
    expected_rows: Optional[List[Dict[str, Any]]],
    actual: Optional[pd.DataFrame],
    *,
    order_sensitive: bool,
) -> bool:
    """Compare expected records to results, permitting aliases and extra columns."""
    if expected_rows is None or actual is None:
        return False
    if not expected_rows:
        return actual.empty
    if actual.empty or len(expected_rows) != len(actual):
        return False

    expected_columns = list(expected_rows[0])
    expected_column_set = set(expected_columns)
    if not expected_columns or any(set(row) != expected_column_set for row in expected_rows):
        return False
    if len(actual.columns) < len(expected_columns):
        return False

    expected_values = {
        column: [_normalize_expected_value(row[column]) for row in expected_rows]
        for column in expected_columns
    }
    candidates = {}
    for column in expected_columns:
        wanted = expected_values[column]
        candidates[column] = []
        for index in range(len(actual.columns)):
            found = [
                _normalize_expected_value(value)
                for value in actual.iloc[:, index].tolist()
            ]
            matches = found == wanted if order_sensitive else Counter(found) == Counter(wanted)
            if matches:
                candidates[column].append(index)
        if not candidates[column]:
            return False

    ordered_columns = sorted(expected_columns, key=lambda column: len(candidates[column]))

    def has_matching_projection(position: int, selected: Dict[str, int]) -> bool:
        if position == len(ordered_columns):
            expected_tuples = [
                tuple(_normalize_expected_value(row[column]) for column in expected_columns)
                for row in expected_rows
            ]
            actual_tuples = [
                tuple(
                    _normalize_expected_value(
                        actual.iloc[row_index, selected[column]]
                    )
                    for column in expected_columns
                )
                for row_index in range(len(actual))
            ]
            if order_sensitive:
                return actual_tuples == expected_tuples
            return Counter(actual_tuples) == Counter(expected_tuples)

        column = ordered_columns[position]
        used_indices = set(selected.values())
        for index in candidates[column]:
            if index in used_indices:
                continue
            selected[column] = index
            if has_matching_projection(position + 1, selected):
                return True
            del selected[column]
        return False

    return has_matching_projection(0, {})


def _validate_user_dataset_bank(bank: Dict[str, Any]) -> None:
    questions = bank.get("questions")
    allowed_tables = set(bank.get("allowed_tables", []))
    if bank.get("dataset_id") != "ds507_ecommerce":
        raise ValueError("The user-dataset runner only supports the DS-507 e-commerce bank.")
    if bank.get("seed_sql") != "tests/fixtures/ds507_ecommerce.sql":
        raise ValueError("The evaluation bank points to an unexpected SQL fixture.")
    if not isinstance(questions, list) or len(questions) < 15:
        raise ValueError("The evaluation bank must contain at least 15 questions.")
    if not allowed_tables:
        raise ValueError("The evaluation bank must declare its allowed tables.")

    question_ids = [item.get("id") for item in questions]
    if any(not question_id for question_id in question_ids) or len(set(question_ids)) != len(question_ids):
        raise ValueError("Evaluation question IDs must be present and unique.")

    supported_count = 0
    for item in questions:
        if item.get("dataset") != bank["dataset_id"]:
            raise ValueError(f"{item.get('id')}: question dataset does not match the bank.")
        expected_tables = set(item.get("expected_tables", []))
        if not expected_tables.issubset(allowed_tables):
            raise ValueError(f"{item.get('id')}: expected tables are outside the allowlist.")
        if item.get("expected_behavior") == "sql_success":
            supported_count += 1
            if not item.get("reference_sql") or not isinstance(item.get("expected_result"), list):
                raise ValueError(f"{item.get('id')}: supported questions need SQL and expected rows.")
        elif item.get("reference_sql") is not None or item.get("expected_result") is not None:
            raise ValueError(f"{item.get('id')}: non-SQL questions must not define reference results.")
    if supported_count == 0:
        raise ValueError("The evaluation bank must include supported SQL questions.")


def _metric(numerator: int, denominator: int) -> Dict[str, Any]:
    return {
        "numerator": numerator,
        "denominator": denominator,
        "percent": round(numerator / denominator * 100, 2) if denominator else None,
    }


def run_user_dataset_evaluation(
    limit: Optional[int] = None,
    delay_between_requests: float = 8.0,
    seed_dataset: bool = False,
    report_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Evaluate the configured user-dataset path against its isolated PostgreSQL fixture."""
    from backend.database.query_executor import QueryExecutor
    from backend.services.dataset_context import DatasetContext
    from backend.services.llm_service import GeminiLLMService
    from backend.services.nl2sql_service import NL2SQLService
    from backend.services.question_orchestrator import QuestionOrchestrator
    from backend.services.schema_linking import SchemaInspector, SchemaLinker
    from backend.services.semantic_search_service import SemanticSearchService

    bank_path = BASE_DIR / "data" / "evaluation" / "ds507_ecommerce_questions.json"
    bank = json.loads(bank_path.read_text(encoding="utf-8"))
    _validate_user_dataset_bank(bank)
    questions = bank["questions"]
    if limit is not None:
        if limit < 1:
            raise ValueError("The evaluation limit must be at least one.")
        questions = questions[:limit]

    database_url = os.environ.get("DATASENSE_TEST_DATABASE_URL")
    if not database_url:
        raise RuntimeError(
            "Set DATASENSE_TEST_DATABASE_URL to run against an isolated PostgreSQL test database."
        )
    parsed_url = make_url(database_url)
    database_name = parsed_url.database
    if not database_name or not re.search(
        r"(?:^|[_-])tests?$",
        database_name,
        flags=re.IGNORECASE,
    ):
        raise ValueError(
            "Evaluation requires a dedicated PostgreSQL database ending in '_test' or '_tests'."
        )

    base_settings = get_settings()
    if base_settings.llm.provider.casefold() != "gemini":
        raise ValueError("This benchmark requires the configured Gemini provider.")
    if not base_settings.llm.api_key:
        raise RuntimeError("LLM_API_KEY is required for a live evaluation; no requests were sent.")

    evaluation_settings = replace(
        base_settings,
        db=replace(
            base_settings.db,
            name=database_name,
            allowed_query_tables=tuple(bank["allowed_tables"]),
        ),
    )
    engine = create_engine(database_url, pool_pre_ping=True)
    output_path = report_path or (
        BASE_DIR / "reports" / "ds507_ecommerce_evaluation.json"
    )
    if not output_path.is_absolute():
        output_path = BASE_DIR / output_path

    try:
        if seed_dataset:
            fixture_path = BASE_DIR / "tests" / "fixtures" / "ds507_ecommerce.sql"
            with engine.begin() as connection:
                for statement in fixture_path.read_text(encoding="utf-8").split(";"):
                    if statement.strip():
                        connection.exec_driver_sql(statement)

        context = DatasetContext.from_settings(evaluation_settings)
        inspector = SchemaInspector(engine=engine)
        actual_schema = inspector.introspect(force_refresh=True)
        missing_tables = set(bank["allowed_tables"]) - set(actual_schema.tables)
        if missing_tables:
            raise RuntimeError(
                "The evaluation database is missing required tables: "
                + ", ".join(sorted(missing_tables))
            )
        expected_columns = {
            (table, column)
            for item in questions
            for table, columns in item.get("expected_columns", {}).items()
            for column in columns
        }
        missing_columns = sorted(
            (table, column)
            for table, column in expected_columns
            if column not in actual_schema.tables[table].columns
        )
        if missing_columns:
            formatted = ", ".join(f"{table}.{column}" for table, column in missing_columns)
            raise RuntimeError(
                "The evaluation database is missing required columns: " + formatted
            )
        linker = SchemaLinker(inspector=inspector, settings=evaluation_settings)
        executor = QueryExecutor(
            settings=evaluation_settings,
            engine=engine,
            schema_inspector=inspector,
        )
        llm = GeminiLLMService(settings=evaluation_settings)
        nl2sql = NL2SQLService(
            settings=evaluation_settings,
            llm_service=llm,
            schema_linker=linker,
            query_executor=executor,
        )
        orchestrator = QuestionOrchestrator(
            llm_service=llm,
            nl2sql_service=nl2sql,
            semantic_search_service=SemanticSearchService(engine=engine),
            settings=evaluation_settings,
        )

        question_results = []
        for index, item in enumerate(questions, 1):
            print(f"[{index}/{len(questions)}] {item['id']}: {item['question']}")
            reference_result = None
            reference_matches_expected = None
            reference_execution_seconds = 0.0
            if item.get("reference_sql"):
                reference_result = executor.execute(
                    item["reference_sql"],
                    dataset_context=context,
                )
                reference_execution_seconds = reference_result.execution_time_seconds
                reference_matches_expected = bool(
                    reference_result.success
                    and results_match_expected(
                        item["expected_result"],
                        reference_result.data,
                        order_sensitive=item.get("order_sensitive", False),
                    )
                )

            response = orchestrator.process_question(item["question"])
            execution = response.execution_result
            expected_behavior = item["expected_behavior"]
            if expected_behavior == "sql_success":
                behavior_correct = (
                    response.status == "success"
                    and response.is_valid_sql
                    and execution is not None
                    and execution.success
                )
            elif expected_behavior == "clarification_required":
                behavior_correct = response.status == "clarification_required"
            elif expected_behavior == "unsupported_or_clarification":
                behavior_correct = response.status in {
                    "unsupported",
                    "clarification_required",
                }
            else:
                behavior_correct = response.status == "unsupported"

            generated_matches_expected = bool(
                expected_behavior == "sql_success"
                and execution is not None
                and execution.success
                and reference_matches_expected
                and results_match_expected(
                    item["expected_result"],
                    execution.data,
                    order_sensitive=item.get("order_sensitive", False),
                )
            )

            linking = response.schema_linking
            selected_tables = set(linking.relevant_tables) if linking else set()
            expected_tables = set(item.get("expected_tables", []))
            table_recall = (
                len(selected_tables.intersection(expected_tables)) / len(expected_tables)
                if expected_tables
                else None
            )
            table_precision = (
                len(selected_tables.intersection(expected_tables)) / len(selected_tables)
                if selected_tables and expected_tables
                else None
            )
            expected_columns = {
                (table, column)
                for table, columns in item.get("expected_columns", {}).items()
                for column in columns
            }
            selected_columns = {
                (table, column)
                for table, columns in (linking.relevant_columns.items() if linking else [])
                for column in columns
            }
            column_recall = (
                len(selected_columns.intersection(expected_columns)) / len(expected_columns)
                if expected_columns
                else None
            )
            execution_seconds = execution.execution_time_seconds if execution else None
            question_result = {
                "id": item["id"],
                "category": item["category"],
                "question": item["question"],
                "expected_behavior": expected_behavior,
                "actual_status": response.status,
                "behavior_correct": behavior_correct,
                "generation_success": response.sql is not None,
                "sql_valid": response.is_valid_sql,
                "execution_success": bool(execution and execution.success),
                "reference_matches_expected": reference_matches_expected,
                "generated_result_matches_expected": generated_matches_expected,
                "expected_tables": sorted(expected_tables),
                "selected_tables": sorted(selected_tables),
                "selected_columns": {
                    table: columns
                    for table, columns in (
                        linking.relevant_columns.items() if linking else []
                    )
                },
                "table_recall": table_recall,
                "table_precision": table_precision,
                "column_recall": column_recall,
                "reference_execution_seconds": round(reference_execution_seconds, 4),
                "sql_execution_seconds": (
                    round(execution_seconds, 4)
                    if execution_seconds is not None
                    else None
                ),
                "total_duration_seconds": round(response.total_duration_seconds, 4),
                "llm_duration_seconds": round(response.llm_duration_seconds, 4),
                "generated_sql": response.sql,
                "answer": response.answer,
                "qualitative_scores": {
                    "correctness": None,
                    "completeness": None,
                    "clarity": None,
                    "grounding_in_result": None,
                    "no_hallucination": None,
                    "total_0_25": None,
                },
                "error_code": response.error_code,
                "error_message": response.error_message,
                "reference_error_code": (
                    reference_result.error_code
                    if reference_result and not reference_result.success
                    else None
                ),
            }
            question_results.append(question_result)
            if delay_between_requests > 0 and index < len(questions):
                time.sleep(delay_between_requests)

        supported = [
            item for item in question_results
            if item["expected_behavior"] == "sql_success"
        ]
        out_of_scope = [
            item for item in question_results
            if item["expected_behavior"] != "sql_success"
        ]
        executions = [item for item in supported if item["execution_success"]]
        exact_results = sum(
            item["generated_result_matches_expected"] for item in supported
        )
        generated = sum(item["generation_success"] for item in supported)
        valid_sql = sum(item["sql_valid"] for item in supported)
        successful_executions = sum(item["execution_success"] for item in supported)
        correct_out_of_scope = sum(item["behavior_correct"] for item in out_of_scope)
        durations = [item["total_duration_seconds"] for item in question_results]
        llm_durations = [
            item["llm_duration_seconds"]
            for item in question_results
            if item["llm_duration_seconds"] > 0
        ]
        sql_durations = [
            item["sql_execution_seconds"]
            for item in question_results
            if item["sql_execution_seconds"] is not None
        ]
        table_recalls = [
            item["table_recall"] for item in supported
            if item["table_recall"] is not None
        ]
        column_recalls = [
            item["column_recall"] for item in supported
            if item["column_recall"] is not None
        ]

        category_metrics = {}
        for category in sorted({item["category"] for item in question_results}):
            category_items = [
                item for item in question_results if item["category"] == category
            ]
            category_supported = [
                item for item in category_items
                if item["expected_behavior"] == "sql_success"
            ]
            category_metrics[category] = {
                "question_count": len(category_items),
                "behavior_correct": _metric(
                    sum(item["behavior_correct"] for item in category_items),
                    len(category_items),
                ),
                "exact_result_rate_supported": _metric(
                    sum(
                        item["generated_result_matches_expected"]
                        for item in category_supported
                    ),
                    len(category_supported),
                ),
            }

        report = {
            "evaluation_id": "DS-508",
            "evaluation_timestamp": datetime.now().isoformat(),
            "environment": {
                "postgresql": "real",
                "llm": "Gemini live",
                "provider": evaluation_settings.llm.provider,
                "model": evaluation_settings.llm.model,
                "dataset_id": bank["dataset_id"],
                "database_name": database_name,
                "dataset_seeded_by_runner": seed_dataset,
            },
            "question_count": len(question_results),
            "metrics": {
                "sql_generation_rate_supported": _metric(generated, len(supported)),
                "valid_sql_rate_supported": _metric(valid_sql, len(supported)),
                "execution_success_rate_supported": _metric(
                    successful_executions, len(supported)
                ),
                "exact_result_rate_supported": _metric(
                    exact_results, len(supported)
                ),
                "exact_result_rate_executed": _metric(
                    exact_results, len(executions)
                ),
                "out_of_scope_behavior_accuracy": _metric(
                    correct_out_of_scope, len(out_of_scope)
                ),
                "mean_table_recall": (
                    round(statistics.mean(table_recalls), 4)
                    if table_recalls
                    else None
                ),
                "mean_column_recall": (
                    round(statistics.mean(column_recalls), 4)
                    if column_recalls
                    else None
                ),
                "mean_total_duration_seconds": (
                    round(statistics.mean(durations), 4) if durations else None
                ),
                "median_total_duration_seconds": (
                    round(statistics.median(durations), 4) if durations else None
                ),
                "mean_llm_duration_seconds": (
                    round(statistics.mean(llm_durations), 4)
                    if llm_durations
                    else None
                ),
                "mean_sql_execution_seconds": (
                    round(statistics.mean(sql_durations), 4)
                    if sql_durations
                    else None
                ),
            },
            "metric_denominators": {
                "supported_questions": len(supported),
                "expected_out_of_scope_questions": len(out_of_scope),
                "successfully_executed_questions": len(executions),
                "llm_calls_with_reported_duration": len(llm_durations),
            },
            "category_metrics": category_metrics,
            "qualitative_rubric": {
                "scores": "Not scored automatically; fill per question after human review.",
                "dimensions": [
                    "correctness",
                    "completeness",
                    "clarity",
                    "grounding_in_result",
                    "no_hallucination",
                ],
                "scale": "0-5 per dimension",
            },
            "questions": question_results,
        }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"DS-508 report saved to: {output_path}")
        print(
            "Exact result rate: "
            f"{exact_results}/{len(supported)} supported questions; "
            "out-of-scope behavior: "
            f"{correct_out_of_scope}/{len(out_of_scope)} expected out-of-scope questions."
        )
        return report
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the DataSense NL2SQL benchmark.")
    parser.add_argument(
        "limit",
        nargs="?",
        type=int,
        help="Limit Baseline A to the first N questions.",
    )
    parser.add_argument(
        "--user-dataset",
        action="store_true",
        help="Run the DS-508 full-pipeline benchmark on its dedicated test database.",
    )
    parser.add_argument(
        "--seed-test-dataset",
        action="store_true",
        help="Explicitly recreate the ds507_* fixture tables in the dedicated test database.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=8.0,
        help="Seconds between user-dataset questions (default: 8).",
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="Optional output report path for --user-dataset.",
    )
    args = parser.parse_args()
    if args.user_dataset:
        run_user_dataset_evaluation(
            limit=args.limit,
            delay_between_requests=args.delay,
            seed_dataset=args.seed_test_dataset,
            report_path=args.report,
        )
    elif args.seed_test_dataset or args.report:
        parser.error("--seed-test-dataset and --report require --user-dataset.")
    else:
        run_evaluation(limit=args.limit)


if __name__ == "__main__":
    main()

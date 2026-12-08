# DATASENSE - WEEK 3 BACKEND & AI VERIFICATION REPORT

**Audit date:** 2026-11-18  
**Scope:** Responsible B - Backend and AI, Week 3 only  
**Verdict:** **WEEK 3 PARTIALLY COMPLETE**

## 1. Executive summary

Responsible B has implemented and demonstrated every primary Week 3 surface: Gemini integration, live PostgreSQL schema introspection, schema linking, NL2SQL orchestration, read-only SQL execution, Streamlit integration, a 30-question dataset, and Baseline A evaluation.

The real 30-question Baseline A run generated and executed every question. It obtained an execution accuracy of 93.33%: 28/30 questions matched the trusted reference results. Two generated answers differed semantically or in result shape (IDs 15 and 17).

One repeatable defect was fixed and revalidated: SQL execution timing could report `0.0` for fast queries, and the configured LLM timeout was not passed to the Gemini SDK. Both issues are now corrected.

## 2. Repository inspection

The Week 3 implementation is present in:

- `backend/config/settings.py`
- `backend/services/llm_service.py`
- `backend/services/schema_linking.py`
- `backend/services/nl2sql_service.py`
- `backend/database/query_executor.py`
- `app.py`
- `scripts/evaluate_baseline_a.py`
- `data/evaluation/questions.json`
- `tests/test_*.py`
- `reports/baseline_a_results.json`

Git working-tree changes show Responsible B deliverables as untracked or modified files. No evidence was found that the audit itself modified Responsible A's Olist import or semantic-search modules. One `scripts/05_import_postgresql.py` difference exists between the inspected pre-Sprint and current commit history, but it is in Responsible A's data-pipeline history and was not changed by this audit.

## 3. Gemini API verification

- Official SDK: `google-genai`
- API key: loaded by `python-dotenv` from `LLM_API_KEY`
- Model: `gemini-3.1-flash-lite`
- Client: lazy `genai.Client(api_key=...)`
- Real connectivity test: **PASS**
- Live response: success, no secret exposure
- Live duration: 4.146 seconds after timeout correction
- Missing-key behavior: explicit `LLMResponse(success=False, ...)`
- HTTP 429: returned immediately without retry
- 4xx: returned immediately
- 5xx and unexpected errors: exponential retry up to `max_retries=3`

The `request_timeout_seconds` setting was previously declared but unused. It is now passed to the SDK as `types.HttpOptions(timeout=...)`.

## 4. Schema linking verification

Live PostgreSQL discovery found:

```text
customers
orders
order_items
order_payments
order_reviews
```

Foreign keys:

```text
orders.customer_id -> customers.customer_id
order_items.order_id -> orders.order_id
order_payments.order_id -> orders.order_id
order_reviews.order_id -> orders.order_id
```

Five live linking tests selected tables and relationships from database metadata. Examples:

| Question | Selected tables | Relationships |
|---|---|---|
| How many orders were placed? | `orders` | None |
| Total revenue from product sales? | `order_items`, `orders` | `order_items.order_id = orders.order_id` |
| Average review score? | `order_reviews`, `orders` | `order_reviews.order_id = orders.order_id` |
| Brazilian states with highest customer count? | `customers` | None |
| Average review score for delivered orders? | `orders`, `order_reviews` | `order_reviews.order_id = orders.order_id` |

Schema linking is dynamic and uses SQLAlchemy inspection. A minor limitation remains: selected column lists can be empty for semantic words such as "revenue" or "customer", even though relevant tables are selected correctly.

## 5. NL2SQL verification

The full 30-question real Baseline A run produced an executable SQL query for all 30 questions and executed all 30 against PostgreSQL.

It covered:

- COUNT, SUM, AVG, MAX and GROUP BY
- ORDER BY and LIMIT
- Date and year filters
- French and English questions
- Single-table and multi-table JOIN queries
- CTE-style SQL from the executor tests

The run completed with:

```text
SQL Generation Success Rate: 100.00%
SQL Execution Success Rate: 100.00%
Execution Accuracy: 93.33%
Error Rate: 6.67%
Average Response Time: 2.345 seconds
```

The mismatches were:

- ID 15: generated a count plus an extra `SUM(payment_value)` column instead of only the payment breakdown reference SQL.
- ID 17: generated all states ranked by customer count instead of the reference SQL's top five.

These do not indicate SQL syntax or database failure, but they show incomplete exact-result behavior for the benchmark.

## 6. SQL execution and security

Live PostgreSQL connectivity: **PASS**  
pgvector extension: **present**  

Row counts observed:

```text
customers: 60
orders: 100
order_items: 132
order_payments: 100
order_reviews: 89
```

Validation tests passed for `SELECT` and `WITH ... SELECT`. Mutation starts and multi-statements were rejected.

The executor sets `statement_timeout` and uses a read-only SQLAlchemy transaction in the execution path. It fetches only up to the configured row limit and returns database errors without exposing credentials.

Identified limitation: `FORBIDDEN_KEYWORDS` is applied to comment-stripped SQL without removing SQL string literals, so harmless text such as `'DROP TABLE'` could be rejected. This is conservative, but Week 3 advanced AST validation was not required.

## 7. Streamlit verification

Streamlit was started with:

```text
python -m streamlit run app.py --server.headless true --server.port 8501
```

HTTP verification returned `200` on `http://localhost:8501`. The application code preserves the existing CSV tab and adds NL2SQL controls, generated SQL display, execution status, explanations, result tables, charts and error states.

No visual browser automation was available in this environment, so pixel-level layout verification is not claimed.

## 8. Evaluation dataset

The reference dataset contains exactly 30 entries.

Verified:

- 30 unique IDs
- 30 unique questions
- 15 English and 15 French questions
- Reference SQL present for every item
- `expected_tables` present for every item
- Valid JSON load

## 9. Baseline A verification

The evaluation script:

- loads the 30-question JSON dataset
- executes reference SQL
- invokes the real Gemini-backed NL2SQL pipeline
- executes generated SQL
- compares `DataFrames`
- records individual failures
- calculates generation, execution, accuracy and timing metrics

The independent rerun overwrote `reports/baseline_a_results.json` with 30 real question results.

Metric correctness:

- Generation success: 30/30
- Execution success: 30/30
- Accuracy: 28/30
- Average response time: independently reported as 2.345 seconds
- Exact Match: not implemented; not required for Week 3

## 10. Regression testing

Initial test run: **29 passed, 1 failed**.

Failure: `test_execute_valid_query` observed `execution_time_seconds == 0.0` for a very fast query.

Post-fix test run: **30 passed**.

Real Gemini connectivity was retested after the timeout correction and passed.

## 11. Bugs identified

### CRITICAL

None found.

### HIGH

None found.

### MEDIUM

- **M01 - Timing precision**  
  File: `backend/database/query_executor.py`  
  Issue: `time.time()` can round a fast query to `0.0`.  
  Impact: UI metrics and tests can show zero duration.  
  Root cause: wall-clock timing with insufficient precision.  
  Correction: replaced timing with `time.perf_counter()` and six-decimal rounding.

- **M02 - Benchmark mismatches**  
  Files: `scripts/evaluate_baseline_a.py`, `backend/services/nl2sql_service.py`, `data/evaluation/questions.json`  
  IDs 15 and 17 generated different result shapes from trusted reference SQL.  
  Impact: Baseline A execution accuracy is 93.33%, not 100%.  
  Root cause: prompt/generation did not return exactly the reference metric or row limit.

- **M03 - LLM timeout configuration unused**  
  File: `backend/services/llm_service.py`  
  Issue: `LLM_TIMEOUT_SECONDS` was read but never sent to the SDK.  
  Impact: timeout behavior could depend on SDK defaults.  
  Correction: configured `types.HttpOptions(timeout=seconds*1000)` when creating the Gemini client.

### LOW

- `relevant_columns` may omit semantically implied columns that are not explicit words in the question.
- Streamlit is not visually screenshot-tested in this environment.

## 12. Corrections performed

- Added high-resolution execution timing.
- Passed the configured timeout to the Gemini SDK.
- Reran all tests: 30 passed.
- Reran a real Gemini connectivity request successfully.
- Reran the full 30-question Baseline A evaluation.
- Verified Streamlit HTTP availability.

No database data, embeddings infrastructure or Responsible A module was modified.

## 13. Final acceptance matrix

| ID | Task | Expected result | Evidence | Status |
|---|---|---|---|---|
| B01 | Gemini integration | Real API response | Live SDK call succeeded | PASS |
| B02 | Model configuration | Free Tier model configured | `gemini-3.1-flash-lite` live response | PASS |
| B03 | Schema introspection | PostgreSQL metadata | 5 tables and 4 foreign keys discovered | PASS |
| B04 | Schema linking | Relevant schema selected | 5 live linking cases passed | PASS |
| B05 | NL2SQL | Valid SQL generated | 30/30 generated in real evaluation | PASS |
| B06 | SQL execution | Actual database results | 30/30 executed successfully | PASS |
| B07 | Streamlit integration | Complete interaction | HTTP 200; workflow present in `app.py` | PARTIAL |
| B08 | Evaluation script | Automated execution | Full 30-question script run | PASS |
| B09 | Reference dataset | 30 usable questions | 30 unique questions and SQL entries | PASS |
| B10 | Baseline A | Real metrics | 100% generation, 100% execution, 93.33% accuracy | PARTIAL |
| B11 | Error handling | Failures handled correctly | Missing key, 4xx/429, SQL rejection tests | PASS |
| B12 | Regression | Previous work preserved | 30 tests passed; no data modification | PASS |

## 14. Remaining blockers

- There is no 100% NL2SQL exact-result target in the supplied Week 3 acceptance criteria, but IDs 15 and 17 remain benchmark misses.
- Pixel-level Streamlit interaction was not browser-automated.
- SQLGlot AST validation is intentionally out of scope for Week 3.

## 15. Recommendations before Week 4

1. Tighten prompt instructions to return only requested metric columns and exact result limits.
2. Add focused regression questions for payment breakdown and top-N customer-state ranking.
3. Improve column detection with an explicit semantic-to-column mapping or metadata keyword fallback.
4. Keep Baseline A free of embeddings and RAG.
5. Commit Responsible B changes to version control before starting Week 4.

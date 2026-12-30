"""Focused tests for PostgreSQL AST validation and result-limit enforcement."""

import pytest

from backend.security.sql_validator import SQLValidationCode, SQLValidator


@pytest.fixture
def validator():
    return SQLValidator(default_limit=100, max_limit=1000)


TABLES = {"arxiv_papers"}


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM arxiv_papers",
        "SELECT * FROM arxiv_papers WHERE categories = 'cs.AI'",
        "SELECT * FROM arxiv_papers ORDER BY update_date DESC",
        "SELECT categories, COUNT(*) FROM arxiv_papers GROUP BY categories",
        "SELECT categories, COUNT(*) FROM arxiv_papers GROUP BY categories HAVING COUNT(*) > 1",
        "SELECT * FROM arxiv_papers LIMIT 50",
        "SELECT * FROM arxiv_papers LIMIT 0001",
        "SELECT * FROM arxiv_papers OFFSET 10",
        "SELECT * FROM arxiv_papers OFFSET 500",
        "SELECT * FROM arxiv_papers p JOIN arxiv_papers p2 ON p2.id = p.id",
        "SELECT * FROM arxiv_papers p JOIN arxiv_papers p2 ON p2.id = p.id "
        "JOIN arxiv_papers p3 ON p3.id = p2.id",
        "SELECT COUNT(*) FROM arxiv_papers",
        "SELECT AVG(jsonb_array_length(authors_parsed)) FROM arxiv_papers",
        "SELECT DISTINCT categories FROM arxiv_papers",
        "SELECT * FROM arxiv_papers WHERE id IN (SELECT id FROM arxiv_papers)",
        "WITH recent AS (SELECT * FROM arxiv_papers) SELECT * FROM recent",
        "WITH recent AS (SELECT * FROM arxiv_papers), papers_cte AS "
        "(SELECT * FROM arxiv_papers) SELECT * FROM recent JOIN papers_cte ON TRUE",
        "SELECT id FROM arxiv_papers UNION SELECT id FROM arxiv_papers",
        "SELECT id FROM arxiv_papers UNION ALL SELECT id FROM arxiv_papers",
        "SELECT /* safe comment */ * FROM arxiv_papers -- trailing comment",
        "SELECT * FROM arxiv_papers;",
        "SELECT DATE_TRUNC('month', update_date) FROM arxiv_papers",
        "SELECT EXTRACT(YEAR FROM update_date) FROM arxiv_papers",
        "SELECT COALESCE(doi, 'unknown') FROM arxiv_papers",
        (
            "SELECT category, COUNT(*) FROM arxiv_papers "
            "CROSS JOIN LATERAL unnest(string_to_array(categories, ' ')) AS category "
            "GROUP BY category"
        ),
        (
            "SELECT id FROM arxiv_papers WHERE to_tsvector('english', title || ' ' || abstract) "
            "@@ plainto_tsquery('english', 'neural networks')"
        ),
        "SELECT AVG(jsonb_array_length(authors_parsed)) FROM arxiv_papers",
        "SELECT id FROM arxiv_papers WHERE doi IS NOT NULL AND license IS NULL",
    ],
)
def test_allows_supported_read_queries(validator, sql):
    result = validator.validate(sql, allowed_tables=TABLES)

    assert result.valid
    assert result.statement_count == 1
    assert result.sql


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO arxiv_papers (id) VALUES ('x')",
        "UPDATE arxiv_papers SET categories = 'paid'",
        "DELETE FROM arxiv_papers",
        "MERGE INTO arxiv_papers USING arxiv_papers ON TRUE WHEN MATCHED THEN DELETE",
        "DROP TABLE arxiv_papers",
        "ALTER TABLE arxiv_papers ADD COLUMN unsafe TEXT",
        "CREATE TABLE unsafe (id INT)",
        "TRUNCATE arxiv_papers",
        "GRANT SELECT ON arxiv_papers TO PUBLIC",
        "REVOKE SELECT ON arxiv_papers FROM PUBLIC",
        "CALL do_something()",
        "DO $$ BEGIN PERFORM 1; END $$",
        "EXECUTE 'SELECT 1'",
        "SET statement_timeout = 0",
        "RESET statement_timeout",
        "BEGIN",
        "COMMIT",
        "SELECT * INTO copied_papers FROM arxiv_papers",
        "SELECT * FROM arxiv_papers FOR UPDATE",
        "SELECT * FROM arxiv_papers FOR SHARE",
        "SELECT 1; DELETE FROM arxiv_papers",
        "SELECT 1; DROP TABLE arxiv_papers",
        "WITH bad AS (DELETE FROM arxiv_papers RETURNING *) SELECT * FROM bad",
        "SELECT * FROM missing_table",
        "SELECT * FROM pg_catalog.pg_tables",
        "SELECT * FROM information_schema.tables",
        "SELECT FROM WHERE",
        "",
        "   ",
        "-- only a comment",
        "SELECT * FROM arxiv_papers LIMIT -1",
        "SELECT * FROM arxiv_papers LIMIT 1.5",
        "SELECT * FROM arxiv_papers LIMIT ALL",
        "SELECT * FROM arxiv_papers LIMIT $1",
        "SELECT * FROM arxiv_papers WHERE id = $1",
        "SELECT * FROM arxiv_papers OFFSET -1",
        "SELECT * FROM arxiv_papers OFFSET 1001",
        "SELECT * FROM arxiv_papers OFFSET :offset",
        "SELECT pg_sleep(1)",
        "SELECT pg_read_file('/etc/passwd')",
        "SELECT pg_catalog.pg_read_file('/etc/passwd')",
        "SELECT (SELECT pg_sleep(1))",
        "SELECT id FROM arxiv_papers UNION ALL SELECT pg_sleep(1)",
        "SELECT * FROM generate_series(1, 1000000000)",
        "SELECT set_config('statement_timeout', '0', false)",
        "SELECT nextval('arxiv_papers_seq')",
        "SELECT public.custom_function(1)",
        "SELECT unknown_function(1)",
    ],
)
def test_rejects_unsafe_or_invalid_queries(validator, sql):
    result = validator.validate(sql, allowed_tables=TABLES)
    assert not result.valid
    assert result.error_code is not None


def test_reports_multiple_statements_even_with_comments(validator):
    result = validator.validate("SELECT 1 -- first query\n; /* separator */ DELETE FROM arxiv_papers")

    assert not result.valid
    assert result.error_code is SQLValidationCode.MULTIPLE_STATEMENTS
    assert result.statement_count == 2


def test_trailing_semicolon_and_comment_are_a_single_statement(validator):
    result = validator.validate("SELECT 1; -- allowed trailing comment")

    assert result.valid
    assert result.statement_count == 1


def test_statement_count_and_error_code_for_parse_error(validator):
    result = validator.validate("SELECT FROM WHERE")

    assert not result.valid
    assert result.error_code is SQLValidationCode.SQL_PARSE_ERROR


def test_default_limit_is_added(validator):
    result = validator.validate("SELECT * FROM arxiv_papers", allowed_tables=TABLES)

    assert result.valid
    assert result.limit_applied
    assert result.result_limit == 100
    assert result.sql.endswith("LIMIT 100")
    assert "FROM public.arxiv_papers" in result.sql


def test_reasonable_limit_is_preserved(validator):
    result = validator.validate("SELECT * FROM arxiv_papers LIMIT 50", allowed_tables=TABLES)

    assert result.valid
    assert not result.limit_applied
    assert result.result_limit == 50
    assert result.sql.endswith("LIMIT 50")


def test_leading_zero_limit_is_accepted(validator):
    result = validator.validate("SELECT * FROM arxiv_papers LIMIT 0001", allowed_tables=TABLES)

    assert result.valid
    assert result.result_limit == 1


def test_excessive_limit_is_clamped(validator):
    result = validator.validate("SELECT * FROM arxiv_papers LIMIT 50000", allowed_tables=TABLES)

    assert result.valid
    assert result.limit_applied
    assert result.result_limit == 1000
    assert result.sql.endswith("LIMIT 1000")


@pytest.mark.parametrize(
    ("sql", "expected_limit"),
    [
        ("SELECT * FROM arxiv_papers OFFSET 20", 100),
        (
            "WITH recent AS (SELECT * FROM arxiv_papers LIMIT 5) SELECT * FROM recent",
            100,
        ),
        (
            "SELECT id FROM arxiv_papers UNION ALL SELECT id FROM arxiv_papers",
            100,
        ),
        (
            "SELECT * FROM (SELECT * FROM arxiv_papers LIMIT 5) AS limited",
            100,
        ),
    ],
)
def test_complex_queries_receive_outer_limit_without_changing_inner_limit(
    validator, sql, expected_limit
):
    result = validator.validate(sql, allowed_tables=TABLES)

    assert result.valid
    assert result.result_limit == expected_limit
    assert result.limit_applied
    if "LIMIT 5" in sql:
        assert result.sql.count("LIMIT 5") == 1
        assert result.sql.endswith(f"LIMIT {expected_limit}")


def test_rejects_tables_outside_public_allowlist(validator):
    result = validator.validate(
        "SELECT * FROM arxiv_papers",
        allowed_tables={"papers_semantic"},
    )

    assert not result.valid
    assert result.error_code is SQLValidationCode.FORBIDDEN_TABLE


def test_per_call_allowlists_isolate_olist_and_user_dataset_tables(validator):
    olist_result = validator.validate(
        "SELECT orders.order_id FROM orders",
        allowed_tables={"orders", "customers"},
    )
    user_result = validator.validate(
        "SELECT sales.sale_id FROM sales",
        allowed_tables={"sales"},
    )
    olist_rejects_user = validator.validate(
        "SELECT * FROM sales",
        allowed_tables={"orders", "customers"},
    )
    user_rejects_olist = validator.validate(
        "SELECT * FROM orders",
        allowed_tables={"sales"},
    )

    assert olist_result.valid
    assert user_result.valid
    assert not olist_rejects_user.valid
    assert olist_rejects_user.error_code is SQLValidationCode.FORBIDDEN_TABLE
    assert not user_rejects_olist.valid
    assert user_rejects_olist.error_code is SQLValidationCode.FORBIDDEN_TABLE


def test_allows_only_configured_postgresql_schemas(validator):
    public_result = validator.validate(
        "SELECT * FROM public.orders",
        allowed_tables={"orders"},
        allowed_schemas={"public"},
    )
    private_schema_result = validator.validate(
        "SELECT * FROM analytics.orders",
        allowed_tables={"orders"},
        allowed_schemas={"public"},
    )
    configured_schema_result = validator.validate(
        "SELECT * FROM analytics.orders",
        allowed_tables={"orders"},
        allowed_schemas={"analytics"},
    )
    implicit_public_result = validator.validate(
        "SELECT * FROM orders",
        allowed_tables={"orders"},
        allowed_schemas={"analytics"},
    )
    catalog_result = validator.validate(
        "SELECT * FROM pg_catalog.orders",
        allowed_tables={"orders"},
        allowed_schemas={"public", "pg_catalog"},
    )

    assert public_result.valid
    assert not private_schema_result.valid
    assert private_schema_result.error_code is SQLValidationCode.FORBIDDEN_TABLE
    assert configured_schema_result.valid
    assert not implicit_public_result.valid
    assert implicit_public_result.error_code is SQLValidationCode.FORBIDDEN_TABLE
    assert not catalog_result.valid
    assert catalog_result.error_code is SQLValidationCode.FORBIDDEN_TABLE


def test_allows_joins_between_distinct_authorized_tables(validator):
    result = validator.validate(
        "SELECT o.order_id, c.customer_id FROM orders AS o "
        "JOIN customers AS c ON c.customer_id = o.customer_id",
        allowed_tables={"orders", "customers"},
    )

    assert result.valid
    assert result.referenced_tables == ("customers", "orders")
    assert "public.orders AS o" in result.sql
    assert "public.customers AS c" in result.sql


def test_cte_name_is_not_treated_as_a_database_table(validator):
    result = validator.validate(
        "WITH recent AS (SELECT * FROM arxiv_papers) SELECT * FROM recent",
        allowed_tables=TABLES,
    )

    assert result.valid
    assert result.referenced_tables == ("arxiv_papers",)


def test_nested_cte_name_does_not_hide_outer_catalog_table(validator):
    sql = (
        "SELECT rolname, rolpassword FROM pg_authid "
        "WHERE EXISTS (WITH pg_authid AS (SELECT 1) SELECT 1)"
    )
    result = validator.validate(sql, allowed_tables=TABLES)

    assert not result.valid
    assert result.error_code is SQLValidationCode.FORBIDDEN_TABLE
    assert "pg_authid" in result.referenced_tables


def test_nested_cte_shadow_does_not_hide_allowed_outer_table(validator):
    sql = (
        "SELECT * FROM arxiv_papers "
        "WHERE EXISTS (WITH arxiv_papers AS (SELECT 1) SELECT 1)"
    )
    result = validator.validate(sql, allowed_tables=TABLES)

    assert result.valid
    assert result.referenced_tables == ("arxiv_papers",)
    assert "FROM public.arxiv_papers" in result.sql


def test_database_tables_require_an_explicit_allowlist(validator):
    result = validator.validate("SELECT * FROM arxiv_papers")

    assert not result.valid
    assert result.error_code is SQLValidationCode.FORBIDDEN_TABLE


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT o.id FROM arxiv_papers o JOIN internal_secrets s ON TRUE",
        "WITH secret_rows AS (SELECT * FROM internal_secrets) SELECT * FROM secret_rows",
        "SELECT * FROM (SELECT * FROM internal_secrets) AS nested_rows",
        "SELECT id FROM arxiv_papers UNION ALL SELECT secret_id FROM internal_secrets",
    ],
)
def test_unapproved_table_is_rejected_in_every_query_scope(validator, sql):
    result = validator.validate(sql, allowed_tables=TABLES)

    assert not result.valid
    assert result.error_code is SQLValidationCode.FORBIDDEN_TABLE
    assert "internal_secrets" in result.referenced_tables


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT id FROM arxiv_papers INTERSECT SELECT id FROM arxiv_papers",
        "SELECT id FROM arxiv_papers EXCEPT SELECT id FROM arxiv_papers",
    ],
)
def test_rejects_unapproved_set_operations(validator, sql):
    result = validator.validate(sql, allowed_tables=TABLES)

    assert not result.valid
    assert result.error_code is SQLValidationCode.NON_SELECT_QUERY


def test_named_parameters_survive_sql_normalization(validator):
    result = validator.validate(
        "SELECT * FROM arxiv_papers WHERE id = :id",
        allowed_tables=TABLES,
    )

    assert result.valid
    assert ":id" in result.sql
    assert "FROM public.arxiv_papers" in result.sql


def test_validator_rejects_invalid_limit_configuration():
    with pytest.raises(ValueError):
        SQLValidator(default_limit=100, max_limit=50)


def test_allows_case_expression_while_still_validating_inner_functions(validator):
    safe = validator.validate(
        "SELECT SUM(CASE WHEN EXTRACT(YEAR FROM update_date) = 2024 THEN 1 ELSE 0 END) AS count_2024 FROM arxiv_papers",
        allowed_tables=TABLES,
    )
    assert safe.valid

    unsafe = validator.validate(
        "SELECT CASE WHEN pg_sleep(1) IS NULL THEN 1 ELSE 0 END FROM arxiv_papers",
        allowed_tables=TABLES,
    )
    assert not unsafe.valid
    assert unsafe.error_code is SQLValidationCode.FORBIDDEN_FUNCTION


def test_allows_postgres_date_conversion_aliases_and_rejects_forbidden(validator):
    for sql in (
        "SELECT EXTRACT(YEAR FROM TO_DATE(\"Order Date\", 'MM/DD/YYYY')) AS yr FROM arxiv_papers",
        "SELECT TO_TIMESTAMP('2020-01-01', 'YYYY-MM-DD') FROM arxiv_papers",
        "SELECT TO_CHAR(update_date, 'YYYY-MM') FROM arxiv_papers",
    ):
        result = validator.validate(sql, allowed_tables=TABLES)
        assert result.valid, f"Expected valid SQL: {sql} ({result.error_message})"

    bad = validator.validate("SELECT pg_read_file('/etc/passwd') FROM arxiv_papers", allowed_tables=TABLES)
    assert not bad.valid
    assert bad.error_code is SQLValidationCode.FORBIDDEN_FUNCTION

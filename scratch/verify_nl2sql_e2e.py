
"""
NL2SQL End-to-End verification: 10 live questions through the full pipeline.
"""
import sys
import time

sys.path.insert(0, ".")

from backend.services.nl2sql_service import get_nl2sql_service

svc = get_nl2sql_service()

questions = [
    "How many papers are in the snapshot?",
    "Combien de publications ont été mises à jour en 2020 ?",
    "What are the five most frequent arXiv categories?",
    "Combien d'articles ont un DOI renseigné ?",
    "How many papers were updated each year?",
    "Combien de publications sont associées à la catégorie cs.AI ?",
    "Show five papers about neural networks in the title or abstract.",
    "Quelle est la moyenne du nombre d'auteurs par publication ?",
    "What is the earliest and latest update date in the corpus?",
    "Combien de publications distinctes y a-t-il ?",
]

print("=== NL2SQL END-TO-END PIPELINE VERIFICATION ===\n")
pass_count = 0
for i, q in enumerate(questions, 1):
    print(f"Q{i}: {q}")
    r = svc.process_question(q, execute=True)
    generated_sql = r.sql or "NONE"
    exec_ok = r.execution_result.success if r.execution_result else False
    row_count = r.execution_result.row_count if r.execution_result else 0
    duration = r.total_duration_seconds
    
    print(f"  Status  : {r.status}")
    print(f"  SQL     : {generated_sql[:100]}")
    print(f"  Exec OK : {exec_ok} | Rows: {row_count} | Time: {duration:.2f}s")
    if r.error_message:
        print(f"  ERROR   : {r.error_message}")
    if r.schema_linking:
        print(f"  Tables  : {r.schema_linking.relevant_tables}")
        print(f"  Ops     : {r.schema_linking.detected_operations}")
    print()
    
    if r.status in ("success",) and exec_ok:
        pass_count += 1
    
    time.sleep(4)  # Rate limit: 15 RPM free tier

print(f"=== RESULT: {pass_count}/{len(questions)} pipeline runs PASSED (status=success + exec_ok) ===")

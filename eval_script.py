import os
import json
import requests

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_URL = os.getenv("RAG_BASE_URL", "http://127.0.0.1:8000")
TENANT_ID = os.getenv("RAG_TENANT_ID")
API_KEY = os.getenv("RAG_API_KEY")

if not TENANT_ID or not API_KEY:
    raise SystemExit("Set RAG_TENANT_ID and RAG_API_KEY in .env before running.")

with open("eval_set.json", "r", encoding="utf-8") as f:
    eval_set = json.load(f)

total = len(eval_set)
correct_unknown = 0
correct_answer = 0
unknown_total = 0
answer_total = 0
retrieval_hits = 0
retrieval_total = 0

for item in eval_set:
    q = item["question"]
    should_answer = item["should_answer"]
    expected_source = item.get("expected_source")

    resp = requests.post(
        f"{BASE_URL}/api/v1/query/{TENANT_ID}",
        headers={"x-api-key": API_KEY, "Content-Type": "application/json"},
        json={"query": q}
    )
    data = resp.json()

    has_data = data.get("has_relevant_data", False)
    answer = data.get("answer", "")
    sources = data.get("sources", [])

    if expected_source:
        retrieval_total += 1
        hit = any(s.get("filename") == expected_source for s in sources)
        if hit:
            retrieval_hits += 1
        retrieval_note = f" [Retrieval={'HIT' if hit else 'MISS'}]"
    else:
        retrieval_note = ""

    if should_answer:
        answer_total += 1
        keywords = item.get("expected_answer_keywords", [])
        matched = any(kw.lower() in answer.lower() for kw in keywords)
        if has_data and matched:
            correct_answer += 1
            status = "PASS"
        else:
            status = "FAIL"
    else:
        unknown_total += 1
        if not has_data and "No relevant information" in answer:
            correct_unknown += 1
            status = "PASS"
        else:
            status = "FAIL"

    print(f"[{status}] Q: {q}{retrieval_note}")
    print(f"    has_relevant_data={has_data}, answer_preview={answer[:80]!r}")
    print()

print("=" * 50)
print(f"Answerable questions: {correct_answer}/{answer_total} correct")
print(f"Unanswerable questions: {correct_unknown}/{unknown_total} correct")
print(f"Overall: {correct_answer + correct_unknown}/{total}")
if retrieval_total > 0:
    print(f"Retrieval hit rate: {retrieval_hits}/{retrieval_total} ({100*retrieval_hits/retrieval_total:.1f}%)")
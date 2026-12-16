import json
import requests

BASE_URL = "http://127.0.0.1:8000"
TENANT_ID = "600a5d12-3949-4fe8-b496-5b3e5c7c6bf6"  # aapka tenant id
API_KEY = "tk_22720a09fbc048229bcf6e924f91f452"      # aapka api_key

with open("eval_set.json", "r", encoding="utf-8") as f:
    eval_set = json.load(f)

total = len(eval_set)
correct_unknown = 0
correct_answer = 0
unknown_total = 0
answer_total = 0

for item in eval_set:
    q = item["question"]
    should_answer = item["should_answer"]

    resp = requests.post(
        f"{BASE_URL}/api/v1/query/{TENANT_ID}",
        headers={"x-api-key": API_KEY, "Content-Type": "application/json"},
        json={"query": q}
    )
    data = resp.json()

    has_data = data.get("has_relevant_data", False)
    answer = data.get("answer", "")

    if should_answer:
        answer_total += 1
        # Check if at least one keyword appears in answer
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

    print(f"[{status}] Q: {q}")
    print(f"    has_relevant_data={has_data}, answer_preview={answer[:80]!r}")
    print()

print("=" * 50)
print(f"Answerable questions: {correct_answer}/{answer_total} correct")
print(f"Unanswerable questions: {correct_unknown}/{unknown_total} correct")
print(f"Overall: {correct_answer + correct_unknown}/{total}")
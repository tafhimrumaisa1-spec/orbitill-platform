"""Run the registered FieldPilot cases against a locally configured Groq backend.

This intentionally performs no network call unless --live is supplied and
GROQ_API_KEY exists in the backend process environment.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services.science_api import fieldpilot  # noqa: E402


CASES = ROOT / "tests" / "fieldpilot_cases.json"


def plot(case: dict) -> dict:
    return {
        "id": f"evaluation-{case['id']}", "name": "FieldPilot evaluation plot",
        "centroid": [88.640764, 24.419836], "areaHectares": 2.5,
        "countryCode": "BD", "regionId": case.get("regionId", "BD-RAJ-BARIND"),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Call Groq and the scientific providers.")
    parser.add_argument("--output", type=Path, help="Optional JSON result path.")
    args = parser.parse_args()
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    if not args.live:
        print(f"Validated {len(cases)} registered cases. Add --live to execute external providers and Groq.")
        return 0
    results = []
    for case in cases:
        try:
            response = fieldpilot.chat({"plotContext": plot(case), "messages": [{"role": "user", "content": case["prompt"]}], "language": case.get("language", "en")})
            called = [item["tool"] for item in response["executedTools"]]
            results.append({"id": case["id"], "status": "completed", "expectedTools": case.get("expectedTools", []), "calledTools": called, "expectedToolsObserved": all(tool in called for tool in case.get("expectedTools", [])), "answer": response["assistant"]["content"], "evidenceCount": len(response["evidenceReferences"])})
        except Exception as exc:
            results.append({"id": case["id"], "status": "failed", "error": str(exc)})
    destination = args.output or ROOT / "fieldpilot-evaluation.json"
    destination.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    passed = sum(item.get("status") == "completed" for item in results)
    print(f"Completed {passed}/{len(results)} cases. Review {destination}; human scientific review remains required.")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())

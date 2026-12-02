#!/usr/bin/env python
"""Run the DataMind AI evaluation suite and print a metrics report.

Offline (default): deterministic evaluators — SQL safety, numeric tolerance, and
RAG retrieval — no LLM, no API cost.

    python scripts/run_eval.py
    python scripts/run_eval.py --json results.json

Live agent evaluation (routing / NL->SQL) requires a configured provider and is
intentionally separate to avoid unexpected API charges:

    python scripts/run_eval.py --live        # (stub: wire a live provider here)

Run from apps/api (so `import app` resolves), e.g.:
    cd apps/api && python ../../scripts/run_eval.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Make `import app` work regardless of where this script is invoked from.
_API_DIR = Path(__file__).resolve().parent.parent / "apps" / "api"
if _API_DIR.is_dir():
    sys.path.insert(0, str(_API_DIR))


def main() -> int:
    parser = argparse.ArgumentParser(description="DataMind AI evaluation runner")
    parser.add_argument("--json", help="write full results to this JSON file")
    parser.add_argument("--live", action="store_true", help="include live-LLM agent eval (not implemented offline)")
    args = parser.parse_args()

    try:
        from app.evaluation.runner import run_offline
    except ModuleNotFoundError:
        print("ERROR: run this from apps/api so that `import app` works.", file=sys.stderr)
        return 2

    results = run_offline()
    cats = results["categories"]
    print(f"DataMind AI - evaluation ({results['mode']})")
    print(f"  total benchmark cases available: {results['total_cases']}")
    print(f"  SQL safety   : accuracy={cats['sql_safety']['accuracy']} "
          f"unauthorized_rejection={cats['sql_safety']['unauthorized_rejection_rate']}")
    print(f"  Numeric      : accuracy={cats['numeric']['accuracy']}")
    print(f"  Retrieval    : recall@{cats['retrieval']['k']}={cats['retrieval']['recall_at_k']} "
          f"precision@{cats['retrieval']['k']}={cats['retrieval']['precision_at_k']} "
          f"mrr={cats['retrieval']['mrr']}")
    if args.live:
        print("  Live agent eval: configure a provider and extend this script; skipped.")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(results, fh, indent=2)
        print(f"  wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

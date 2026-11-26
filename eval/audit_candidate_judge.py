#!/usr/bin/env python3
"""Judge audit for a saved candidate result, using the same method as the Part B baseline audit.

The Part B audit (eval_run_20261123_184859_judge_audit.json) kept every existing judge
verdict, added an LLM-judge verdict (eval/judge.py, llama3.2:3b) for each human-labelled
answerable item that had none (including abstentions), and then recomputed agreement
with eval/compute_judge_agreement.py. This script does the same on a COPY of the
candidate result; the original result file is never modified. No new answers are
generated: the judge sees only the saved answer and the saved retrieved passages.

    python eval/audit_candidate_judge.py \
        --result eval/results/c1_topk3/eval_run_20261125_184743.json \
        --labels eval/human_faithfulness_labels_c1_topk3.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from judge import judge_faithfulness  # noqa: E402

MIN_LABELS = 8


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--judge-url", default="http://localhost:11434")
    parser.add_argument("--judge-model", default="llama3.2:3b")
    args = parser.parse_args()

    labels = {k: v for k, v in json.loads(args.labels.read_text(encoding="utf-8"))["labels"].items() if v is not None}
    if len(labels) < MIN_LABELS:
        print(f"only {len(labels)} human labels in {args.labels}; at least {MIN_LABELS} are required. Nothing run.")
        return 2

    out = args.result.with_name(args.result.stem + "_judge_audit.json")
    if out.exists():
        print(f"refusing to overwrite {out}")
        return 2
    shutil.copy2(args.result, out)

    result = json.loads(out.read_text(encoding="utf-8"))
    added = 0
    for run in result["runs"]:
        for item in run["items"]:
            if item.get("must_abstain") or item.get("judge") or item["id"] not in labels:
                continue
            contexts = [r for r in item.get("retrieved", []) if r.get("text")]
            if not contexts:
                raise RuntimeError(f"no saved retrieved text for {item['id']}")
            item["judge"] = judge_faithfulness(
                question=item["question"], answer=item["answer"], retrieved=contexts,
                ollama_url=args.judge_url, model=args.judge_model,
            )
            item["judge"]["audit_added"] = True
            added += 1
            print(f"judged {item['id']}: faithful={item['judge']['faithful']}")
    result["judge_audit"] = {"labels": str(args.labels), "verdicts_added": added,
                             "source_result": str(args.result), "judge_model": args.judge_model}
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    # Same agreement calculation as the baseline audit.
    return subprocess.call([sys.executable, str(HERE / "compute_judge_agreement.py"),
                            "--result", str(out), "--labels", str(args.labels)])


if __name__ == "__main__":
    raise SystemExit(main())

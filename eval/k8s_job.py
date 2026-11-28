#!/usr/bin/env python3
"""Entry point of the Part F2 evaluation Job and gate Job.

    python eval/k8s_job.py suite   # Part B suite -> judge audit -> C2 gate
    python eval/k8s_job.py gate    # re-apply the C2 gate to the latest saved result

Both commands read their settings from environment variables, which the Job
manifests set (k8s/eval-job.yaml, k8s/jobs/gate-job.yaml):

    EVAL_API_URL      API Service under test, e.g. http://api-candidate:8000
    EVAL_NAME         label used for the result folder, e.g. candidate-topk3
    EVAL_LABELS       human faithfulness labels for that configuration
    GATE_BASELINE     result file the candidate is compared with
    GATE_CONFIG       C2 thresholds, mounted from the rahbar-release-gate ConfigMap
    RESULTS_ROOT      results volume, e.g. /artifacts/results/k8s
    OLLAMA_URL, EMBED_MODEL, JUDGE_MODEL, EVAL_SEED

Nothing is written inside the image: every file goes under RESULTS_ROOT. The
process exits with the gate's code (0 = PASS, 1 = FAIL), so a failed gate makes
the Kubernetes Job fail and the release script stops before any rollout.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
MIN_LABELS = 8


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def banner(text: str) -> None:
    print(f"\n===== {text} =====", flush=True)


def run(cmd: list[str]) -> int:
    print("$ " + " ".join(cmd), flush=True)
    return subprocess.call(cmd)


def run_gate(candidate: Path, out_dir: Path, tag: str) -> int:
    """Apply eval/check_release_gate.py and keep its full output on the volume."""
    baseline = Path(env("GATE_BASELINE", str(HERE / "results" / "eval_run_20261123_184859_judge_audit.json")))
    config = Path(env("GATE_CONFIG", "/config/release_gate.json"))
    banner(f"C2 release gate ({tag})")
    print(f"baseline:  {baseline}\ncandidate: {candidate}\nthresholds: {config} (ConfigMap rahbar-release-gate)")
    print("threshold file content:")
    print(config.read_text(encoding="utf-8"), flush=True)
    cmd = [
        sys.executable, str(HERE / "check_release_gate.py"),
        "--baseline", str(baseline), "--candidate", str(candidate), "--config", str(config),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    print(proc.stdout, end="")
    print(proc.stderr, end="", file=sys.stderr)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)
    gate_txt = out_dir / f"gate_{tag}_{stamp}.txt"
    gate_txt.write_text(
        f"baseline={baseline}\ncandidate={candidate}\nconfig={config}\n"
        f"pod={env('HOSTNAME', '-')}\n\n{proc.stdout}GATE EXIT CODE: {proc.returncode}\n",
        encoding="utf-8",
    )
    print(f"GATE EXIT CODE: {proc.returncode}")
    print(f"wrote {gate_txt}", flush=True)
    return proc.returncode


def cmd_suite() -> int:
    name = env("EVAL_NAME", "eval")
    api = env("EVAL_API_URL", "http://api:8000")
    ollama = env("OLLAMA_URL", "http://host.minikube.internal:11434")
    labels = Path(env("EVAL_LABELS", str(HERE / "human_faithfulness_labels.json")))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = Path(env("RESULTS_ROOT", "/artifacts/results/k8s")) / f"{name}_{stamp}"
    out_dir.mkdir(parents=True, exist_ok=True)

    banner(f"Part B suite against {api} -> {out_dir}")
    code = run([
        sys.executable, str(HERE / "run_suite.py"),
        "--api", api,
        "--api-mode", "live",
        "--golden", env("EVAL_GOLDEN", str(HERE / "golden.jsonl")),
        "--labels", str(labels),
        "--out-dir", str(out_dir),
        "--embed-url", ollama,
        "--embed-model", env("EMBED_MODEL", "nomic-embed-text"),
        "--judge-url", ollama,
        "--judge-model", env("JUDGE_MODEL", "llama3.2:3b"),
        "--seed", env("EVAL_SEED", "42"),
        "--pointer-file", str(out_dir / "part_b_results.json"),
    ])
    if code != 0:
        print(f"suite failed with exit code {code}; no gate decision", flush=True)
        return 2
    result = sorted(out_dir.glob("eval_run_*.json"))[-1]

    # Same judge audit as Part B/C2: judge every human-labelled answer (abstentions
    # included) so agreement is computed on at least 8 pairs.
    gate_input = result
    label_count = sum(
        v is not None for v in json.loads(labels.read_text(encoding="utf-8")).get("labels", {}).values()
    )
    if label_count >= MIN_LABELS:
        banner("judge audit")
        if run([
            sys.executable, str(HERE / "audit_candidate_judge.py"),
            "--result", str(result), "--labels", str(labels),
            "--judge-url", ollama, "--judge-model", env("JUDGE_MODEL", "llama3.2:3b"),
        ]) == 0:
            gate_input = result.with_name(result.stem + "_judge_audit.json")
    else:
        print(f"only {label_count} labels in {labels}; skipping judge audit", flush=True)

    summary = sorted(out_dir.glob("evaluation_summary_*.md"))
    if summary:
        banner("evaluation summary")
        print(summary[-1].read_text(encoding="utf-8"), flush=True)

    latest = Path(env("RESULTS_ROOT", "/artifacts/results/k8s")) / f"latest_{name}.json"
    latest.write_text(json.dumps({"result": str(gate_input), "api": api, "stamp": stamp}, indent=2) + "\n")
    return run_gate(gate_input, out_dir, name)


def cmd_gate() -> int:
    name = env("EVAL_NAME", "eval")
    root = Path(env("RESULTS_ROOT", "/artifacts/results/k8s"))
    candidate = env("GATE_CANDIDATE")
    if not candidate:
        pointer = root / f"latest_{name}.json"
        if not pointer.exists():
            print(f"no {pointer}; run the evaluation Job for {name} first")
            return 2
        candidate = json.loads(pointer.read_text(encoding="utf-8"))["result"]
    path = Path(candidate)
    return run_gate(path, path.parent, f"{name}_recheck")


def main() -> int:
    command = sys.argv[1] if len(sys.argv) > 1 else "suite"
    if command == "suite":
        return cmd_suite()
    if command == "gate":
        return cmd_gate()
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

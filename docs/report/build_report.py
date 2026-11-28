#!/usr/bin/env python3
"""Build docs/report/RAHBAR_Assignment03_Report.pdf from report.html plus the screenshot appendix.

    python3 docs/report/build_report.py

Screenshots: Fahad's A-E images (docs/report/img/, extracted from his Word document) and our
Part A/C/E/F screenshots (docs/evidence/a3/). They are downscaled to JPEG in
docs/report/appendix/ so the PDF stays small, then the page is printed with headless Chrome.
"""
from __future__ import annotations

import html
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
A3 = ROOT / "docs" / "evidence" / "a3"
IMG = HERE / "img"
OUT = HERE / "appendix"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# (label, caption, source file); order = order in the appendix
FIGURES: list[tuple[str, str, Path]] = [
    ("A1", "Verification report, main corpus (workstation), part 1", IMG / "01_A1_saved_main_corpus_verification_report_1.png"),
    ("A1", "Verification report, main corpus (workstation), part 2", IMG / "02_A1_saved_main_corpus_verification_report_2.png"),
    ("A1", "Batch B verification on the cluster: pass/fail per check with reasons (ingestion Job)", A3 / "A1_batchB_verification_cluster.png"),
    ("A1", "Batch B verification on the cluster, part 1", A3 / "A1_batchB_verification_cluster_1of2.png"),
    ("A1", "Batch B verification on the cluster, part 2", A3 / "A1_batchB_verification_cluster_2of2.png"),
    ("A1", "Batch B quarantine and archive folders (workstation)", IMG / "21_E_4.png"),
    ("A2", "Re-run of ingestion on the unchanged corpus: incremental state check", IMG / "03_A2_incremental_indexing_1.png"),
    ("A2", "Second ingestion on the unchanged corpus: 0 chunks embedded", IMG / "04_A2_Unchanged_Ingestion_Zero_Chunks_1.png"),
    ("A2", "Index rebuild check: 501/501 chunk ids identical", IMG / "05_A2_Baseline_Rebuild_Check_1.png"),
    ("B", "Evaluation summary, all three levels, two repetitions (part 1)", IMG / "06_B_1.png"),
    ("B", "Evaluation summary (part 2)", IMG / "07_B_2.png"),
    ("C2", "Release gate FAILING: C1 candidate before the judge audit", A3 / "C2_gate_failing.png"),
    ("C2", "Release gate PASSING: audited C1 candidate", IMG / "08_C_1.png"),
    ("D1", "One full trace record (part 1)", IMG / "12_D3_2.png"),
    ("D1", "One full trace record (part 2)", IMG / "16_D5_1.png"),
    ("D1", "One full trace record (part 3)", IMG / "17_D5_2.png"),
    ("D2", "Trace tool rebuilding the context and prompt for a trace id", IMG / "09_D1_1.png"),
    ("D3", "Trace metrics summary (all 98 C1 traces)", IMG / "10_D2_1.png"),
    ("D3", "Trace metrics summary over a time window", IMG / "11_D3_1.png"),
    ("D4", "Guardrail replay with the Batch B injected document (trace)", IMG / "13_D4_1.png"),
    ("D4", "Guardrail replay result: injection redacted, no payload in the answer", IMG / "14_D4_2.png"),
    ("D4", "Guardrail tests (14 passed)", IMG / "15_D4_3.png"),
    ("E2", "Coverage BEFORE the new golden questions: 77.5%, exit code 1", A3 / "E2_coverage_before.png"),
    ("E4", "Coverage AFTER the 6 new golden questions: 92.5%, exit code 0", A3 / "E4_coverage_after.png"),
    ("E3", "Batch B drift: comparison with the baseline", IMG / "18_E_1.png"),
    ("E3", "Batch B drift: re-run suite summary", IMG / "19_E_2.png"),
    ("E3", "Batch B ingestion log (E3 collection)", IMG / "20_E_3.png"),
    ("E3", "Batch B accepted / quarantined", IMG / "22_E_5.png"),
    ("E3", "Injection drops in E3 traces", IMG / "23_E_6.png"),
    ("E3", "Collections after E3 (baseline 501, E3 516) and pointer-file hash", IMG / "24_E_7.png"),
    ("F1", "kubectl get all,pvc,configmap,cronjob,job (part 1)", A3 / "F1-a_get_all_namespace_1of2.png"),
    ("F1", "kubectl get all,pvc,configmap,cronjob,job (part 2: PVCs, ConfigMaps)", A3 / "F1-a_get_all_namespace_2of2.png"),
    ("F1", "Data lake, quarantine and archive on the PVC, and pod deletion (the full before/after listing is in eval/results/k8s/f1_pvc_persistence_*.txt)", A3 / "F1-b_pvc_survives_pod_restart.png"),
    ("F2", "Logs of the completed ingestion Job (part 1)", A3 / "F2-a_ingestion_job_logs_1of2.png"),
    ("F2", "Logs of the completed ingestion Job (part 2): 639 chunks embedded", A3 / "F2-a_ingestion_job_logs_2of2.png"),
    ("F2", "CronJob re-run on the unchanged data lake: 0 chunks embedded", A3 / "F2-b_cronjob_rerun_zero_chunks.png"),
    ("F2", "Logs of the completed evaluation Job (part 1)", A3 / "F2-c_eval_job_logs_1of3.png"),
    ("F2", "Logs of the completed evaluation Job (part 2)", A3 / "F2-c_eval_job_logs_2of3.png"),
    ("F2", "Evaluation Job Complete and C2 gate PASS (part 3)", A3 / "F2-c_eval_job_logs_3of3.png"),
    ("F2", "Gate outcome changes after a ConfigMap edit, same image digest", A3 / "F2-d_configmap_changes_gate.png"),
    ("F3", "Candidate stopped by the gate, release blocked, live Deployment unchanged", A3 / "F3-a_candidate_rejected_by_gate.png"),
    ("F3", "Approved release: kubectl rollout status", A3 / "F3-b_release_rollout_status.png"),
    ("F3", "Bad release and kubectl rollout undo (part 1)", A3 / "F3-c_bad_release_rollout_undo_1of2.png"),
    ("F3", "Bad release and kubectl rollout undo (part 2)", A3 / "F3-c_bad_release_rollout_undo_2of2.png"),
    ("F3/F4", "Fresh trace after the undo, read with kubectl logs: previous collection and embedding version", A3 / "F3-d_post_rollback_trace.png"),
    ("F4", "kubectl port-forward and the /metrics endpoint", A3 / "F4-b_metrics_port_forward.png"),
    ("F5", "kubectl top and the measured peaks behind the requests and limits", A3 / "F5_resource_measurements.png"),
]


def main() -> int:
    OUT.mkdir(exist_ok=True)
    figures = []
    missing = []
    for label, caption, src in FIGURES:
        if not src.exists():
            missing.append(src.name)
            continue
        dst = OUT / (src.stem + ".jpg")
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
            subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "72",
                            "-Z", "1800", str(src), "--out", str(dst)],
                           check=True, capture_output=True)
        figures.append(
            f'<figure><figcaption>{html.escape(label)}: {html.escape(caption)}</figcaption>'
            f'<img src="appendix/{dst.name}"></figure>'
        )
    page = (HERE / "report.html").read_text(encoding="utf-8")
    page = page.replace("<!--APPENDIX-->", "\n".join(figures))
    built = HERE / "report_built.html"
    built.write_text(page, encoding="utf-8")
    pdf = HERE / "RAHBAR_Assignment03_Report.pdf"
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", built.as_uri()], check=True, capture_output=True)
    print(f"wrote {pdf} with {len(figures)} screenshots")
    if missing:
        print("not found (skipped):", ", ".join(missing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

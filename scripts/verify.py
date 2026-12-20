"""Check the whole project with one command. No capture, admin rights or API key needed.

    python scripts/verify.py

Runs every offline step from the README and prints PASS or FAIL for each.
All output goes to a temporary folder, so the repository is not changed.
"""
import csv
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
results = []


def step(name, command, expect=None, env=None):
    done = subprocess.run([str(c) for c in command], cwd=ROOT, env=env, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    ok = done.returncode == 0 and (expect is None or expect in done.stdout)
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}", flush=True)
    if not ok:
        print((done.stdout + done.stderr)[-1500:])


def write_upload_burst(path):
    """One window with a 7 MB upload from 192.168.0.5: must raise an alert."""
    from scapy.all import IP, UDP, Ether, Raw, wrpcap

    packets = []
    for i in range(6000):
        pkt = Ether() / IP(src="192.168.0.5", dst="203.0.113.1") / UDP(sport=50000, dport=443) / Raw(b"x" * 1200)
        pkt.time = 1_790_000_000 + i * 0.0008
        packets.append(pkt)
    wrpcap(str(path), packets)


def main():
    py = [sys.executable, "-W", "ignore", "-m"]
    with tempfile.TemporaryDirectory(prefix="team9_") as tmp:
        tmp = Path(tmp)
        env = dict(os.environ, PYTHONIOENCODING="utf-8", ENABLE_MOCK_LLM="true",
                   LLM_REPORT_DB_PATH=str(tmp / "report.db"), LLM_ANOMALY_DB_PATH=str(tmp / "anomaly.db"))
        synthetic, model, log = tmp / "synthetic", tmp / "window.joblib", tmp / "log.csv"

        step("make synthetic captures", [sys.executable, "scripts/make_synthetic.py", "--out", synthetic], env=env)
        step("flow features", py + ["src.features", "--raw", synthetic, "--out", tmp / "flows.csv"], "flows ->", env)
        step("train flow model", py + ["src.train", "--data", tmp / "flows.csv", "--model", tmp / "flow.joblib"],
             "Saved best model", env)
        step("5 s window features", py + ["src.window_features", "--raw", synthetic, "--out", tmp / "windows.csv"],
             "rows ->", env)
        step("train window model on the real data", py + ["src.train_window", "--model", model], "accuracy=", env)
        step("cross-validation on the real data", py + ["src.evaluate_window"], "27 splits", env)

        burst = tmp / "burst.pcap"
        write_upload_burst(burst)
        step("predict with the model in models/", py + ["src.live_predict", "--pcap", burst,
             "--local-ip", "192.168.0.5"], "6000 pkts", env)
        step("predict, save to DB and alert", py + ["src.live_predict", "--model", model, "--pcap", burst,
             "--local-ip", "192.168.0.5", "--log", log, "--save-db", "--anomaly-alert"], "high_upload_volume", env)
        with open(log, encoding="utf-8", newline="") as f:
            row = next(csv.DictReader(f), {})
        ok = row.get("send_bytes") == row.get("total_bytes") and row.get("recv_bytes") == "0"
        results.append(ok)
        print(f"[{'PASS' if ok else 'FAIL'}] prediction log has upload and download bytes")

        step("anomaly check on the saved log", py + ["llm_anomaly.cli", "--csv", log, "--show-all"],
             "high_upload_volume", env)
        step("report: import a log", py + ["llm_report.cli", "ingest", "--csv", "demo/live_youtube.csv"],
             "Ingested 36 rows", env)
        step("report: ask a question", py + ["llm_report.cli", "query", "--query", "오늘 유튜브 얼마나 썼어?",
             "--user-id", "1"], "youtube", env)
        if os.name == "nt":
            step("QoS policy preview", ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "RemoteSigned", "-File",
                 "classroom-demo/team9-qos.ps1", "-PredictionCsv", "classroom-demo/example-predictions.csv"], "46", env)
        else:
            print("[SKIP] QoS policy preview (Windows only)")

    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()

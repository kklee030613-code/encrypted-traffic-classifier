# encrypted-traffic-classifier

**Computer Network Team 9 (PacketSniffers)** — Identifying Applications from Encrypted Network Traffic Using Machine Learning

Most traffic today is encrypted (TLS, QUIC), so we can't look at payloads. Instead we classify which app produced a flow
using only header-level information: packet sizes, directions, timing, and ports.

## Pipeline

```text
capture.py      →  data/raw/<app>/*.pcap        (labeled captures)
features.py     →  data/features.csv             (one row per flow)
train.py        →  models/model.joblib           (best model + report)
live_demo.py    →  real-time classification of live traffic
```

A flow = bidirectional 5-tuple (protocol, IPs, ports), cut into windows of at most 30 s.
Per flow we extract ~40 features: packet/byte counts per direction, size and inter-arrival-time statistics,
rates, and the signed sizes of the first 10 packets (+ = upload, − = download).

Setup
pip install -r requirements.txt
Capturing needs admin rights. Windows: install Npcap and run the terminal as administrator.
macOS/Linux: run with sudo.

Usage
0. Test the pipeline with synthetic data (no capture needed)
python scripts/make_synthetic.py --out data/synthetic
python -m src.features --raw data/synthetic --out data/synthetic_features.csv
python -m src.train --data data/synthetic_features.csv --model models/synthetic.joblib
1. Capture labeled traffic
Use only one app during each capture (close other tabs, pause updates/cloud sync).

python -m src.capture --label youtube   --duration 180 --iface "Wi-Fi"
python -m src.capture --label kakaotalk --duration 180 --iface "Wi-Fi"
python -m src.capture --label game      --duration 180 --iface "Wi-Fi"
python -m src.capture --label web       --duration 180 --iface "Wi-Fi"
Aim for 3+ captures per app, ideally by different members / networks, so the test set can use unseen captures.
Wireshark captures saved as .pcap/.pcapng into data/raw/<app>/ work too.

2. Extract features
python -m src.features --raw data/raw --out data/features.csv
3. Train and evaluate
python -m src.train --data data/features.csv --model models/model.joblib
python -m src.train --data data/features.csv --model models/model_noport.joblib --no-port
Test set = held-out capture files per app (falls back to a random split if an app has only one capture).
Prints accuracy, macro-F1, per-class report, confusion matrix, top features.
--no-port removes server_port — compare both to see how much the model relies on ports vs. traffic shape.
pip install xgboost to also compare an XGBoost model.
4. Live demo
python -m src.live_demo --model models/model.joblib --iface "Wi-Fi"
Week 10: 5-second window model (team plan)
Simpler pipeline used for the demo: every 5 s, count packets/bytes sent and received by this PC and predict the app.

python -m src.window_features --raw data/raw --out data/full_features.csv
python -m src.train_window --data data/full_features.csv --model models/window_model.joblib
python -m src.live_predict --model models/window_model.joblib --iface "Wi-Fi"          # live (admin + Npcap)
python -m src.live_predict --model models/window_model.joblib --pcap some_capture.pcapng # replay a file
Columns, results and the demo record: docs/week10_demo_record.md.

## Week 13: Traffic dashboard and auto QoS

### Replay traffic in the dashboard

1. Open [team9-demo.html](classroom-demo/team9-demo.html) locally in Chrome or Edge. The built-in demo runs offline without Python, packet capture, or administrator access.
2. Click **재생** (Play) to replay the sample or **CSV 열기** (Open CSV) to load [example predictions](classroom-demo/example-predictions.csv) or a [recorded prediction log](demo/live_youtube.csv).
3. Review the current app, the traffic timeline, and each app's share by bytes over the latest 12 five-second windows. The chart shows upload and download separately when the CSV has `send_bytes` and `recv_bytes`. Logs with only `total_bytes` show combined traffic. The share calculation assigns all bytes in a window to its app.

To create your own prediction log, run this from the repository root. Live capture on Windows requires Npcap and an elevated terminal. To replay a capture instead, replace `--iface "Wi-Fi"` with `--pcap <capture-file>`.

```powershell
python -m src.live_predict --model models/window_model.joblib --iface "Wi-Fi" --log demo/team9-predictions.csv
```

The dashboard reads the classifier's `predicted` column or the demo CSV's `prediction` column. A feature CSV with only `app_label` is displayed as labeled capture data.

### Preview a Windows QoS policy

When two adjacent prediction records identify the same app, the demo proposes DSCP 46 for games or KakaoTalk, a 5 Mbps outbound cap for a dedicated YouTube test process, or the default policy for web and other traffic.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\classroom-demo\team9-qos.ps1 -PredictionCsv .\classroom-demo\example-predictions.csv
```

The example ends with two game predictions, so the script proposes DSCP 46. It reads the CSV once per run. To test a policy change, use the script's `Apply`, `Status`, and `Clear` modes in an elevated Windows PowerShell session. See the [Korean guide](team9-classroom-guide-ko.md) for executable paths and cleanup. Windows applies these policies to the selected executable's outbound traffic.

The dashboard's latency panel is a simulation. At 115% load on the modeled 10 Mbps link, it shows 190 ms with QoS off and 24 ms with QoS on. Actual Windows latency and packet loss still need to be measured.

LLM Extensions (Report Chatbot & Anomaly Alert)
Two LLM-powered modules built on top of the 5-second classifier outputs (using Python standard library only; no extra pip packages required):

LLM 리포트·챗봇 (llm_report): Saves predicted app usage into SQLite (traffic_logs), answers natural-language questions (e.g., "오늘 유튜브 얼마나 썼어?"), and generates period usage summaries.
LLM 이상 알림 (llm_anomaly): Uses rule-based heuristics (high traffic volume, late-night upload/traffic, high upload ratio, low confidence/unknown app, unseen server) to pick suspicious traffic candidates, then asks an LLM to review them and reduce false positives before showing alerts. The LLM's assessment is for reference only and should not be treated as a definitive security judgment.
Quick Start (Mock Mode — No API Key Required)
Run all commands from the repository root. By default (ENABLE_MOCK_LLM=true), both modules run locally in Mock mode without calling an external API.

1. Set environment variables
Windows PowerShell:

New-Item -ItemType Directory -Force -Path llm_data | Out-Null
$Env:ENABLE_MOCK_LLM = "true"
$Env:LLM_REPORT_DB_PATH = Join-Path (Get-Location) "llm_data/llm_report.db"
$Env:LLM_ANOMALY_DB_PATH = Join-Path (Get-Location) "llm_data/llm_anomaly.db"
macOS/Linux:

mkdir -p llm_data
export ENABLE_MOCK_LLM="true"
export LLM_REPORT_DB_PATH="$PWD/llm_data/llm_report.db"
export LLM_ANOMALY_DB_PATH="$PWD/llm_data/llm_anomaly.db"
2. Create a test CSV and test Report Chatbot (llm_report)
python -c "from pathlib import Path; Path('llm_data').mkdir(exist_ok=True); Path('llm_data/example.csv').write_text('time,predicted,confidence,total_packet,total_bytes\n12:00:00,youtube,0.8,100,4000000\n', encoding='utf-8')"

python -m llm_report.cli ingest --csv llm_data/example.csv
python -m llm_report.cli query --query "오늘 유튜브 얼마나 썼어?" --user-id 1
For a specific date and period summary:

python -m llm_report.cli ingest --csv llm_data/example.csv --user-id 1 --date 2026-11-26
python -m llm_report.cli summarize --user-id 1 --period-start 2026-11-26T00:00:00 --period-end 2026-11-28T23:59:59
Re-importing the same (user_id, basename(csv), date) replaces previous records for that combination.
Usage duration is estimated from 5-second classification windows.
3. Test Anomaly Alert (llm_anomaly)
python -m llm_anomaly.cli --csv llm_data/example.csv --show-all
Up to 5 rule-matched candidates are sent for LLM review by default (change with --limit).
Use --show-all to also print candidates judged as normal/false positives.
Real-time Classifier + DB Logging & Anomaly Alert
Add --save-db and/or --anomaly-alert to src.live_predict (existing behavior without these flags is unchanged):

python -m src.live_predict --model models/window_model.joblib --iface "Wi-Fi" --save-db --anomaly-alert
python -m src.live_predict --model models/window_model.joblib --pcap some_capture.pcapng --save-db --anomaly-alert
Using a Real LLM (OpenRouter)
Set your API key only as an environment variable in your terminal session (never hardcode or commit keys).

Windows PowerShell:

$sec = Read-Host "OpenRouter API key" -AsSecureString
$Env:OPENROUTER_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
).Trim()
Remove-Variable sec

$Env:LLM_PROVIDER = "openrouter"
$Env:OPENROUTER_MODEL = "openai/gpt-4o-mini"
$Env:ENABLE_MOCK_LLM = "false"
macOS/Linux (bash/zsh):

read -rs -p "OpenRouter API key: " OPENROUTER_API_KEY
echo
export OPENROUTER_API_KEY
export LLM_PROVIDER="openrouter"
export OPENROUTER_MODEL="openai/gpt-4o-mini"
export ENABLE_MOCK_LLM="false"
Real API calls require internet access, may incur charges, and send aggregated usage statistics or anomaly candidate metadata to OpenRouter.

Supported CSV Formats
Both llm_report.cli ingest and llm_anomaly.cli support:

Prediction CSV: Contains predicted or smoothed (smoothed preferred), plus time, confidence, total_packet, total_bytes. (send_bytes is treated as 0 and recv_bytes as total_bytes.)
Feature CSV: Contains app_label, window_start_time (Unix timestamp), total_packet, total_bytes, send_bytes, recv_bytes. (confidence defaults to 1.0.)
Notes
Background traffic (OS updates, cloud sync, DNS) gets the capture's label too. Keep captures clean, or add an
other class captured while idle.
Raw pcaps are git-ignored: they can be large and include private data. Share them via the team drive.
The synthetic data is trivially separable; its 100% accuracy says nothing about real traffic.
Never commit API keys (.env, set_env.ps1, set_env.bat, set_env.sh) or local LLM databases/test files (*.db, llm_data/) to git.
Team
Role	Member
P1 (Leader)	조대현
P2	윤한음
P3	ZHANG ZHAOJU
P4	이상규
Team doc: https://docs.google.com/document/d/12SZTmh0J75AUXhv_bg8-aJhIH3VihcRrUMHkwFEd0nI/edit


### 푸시 전 마지막 확인
```powershell
git status
```

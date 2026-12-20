# encrypted-traffic-classifier

**Computer Network Team 9 (PacketSniffers)**: Identifying Applications from Encrypted Network Traffic Using Machine Learning

Most traffic today is encrypted (TLS, QUIC), so its contents cannot be read. This project predicts which app is in use
from what is still visible: how many packets and bytes this PC sends and receives every 5 seconds.

```text
Wi-Fi / pcap  ->  5 s features  ->  random forest  ->  app name  ->  dashboard, QoS proposal, usage report, anomaly alert
```

The model knows three apps: `youtube`, `kakaotalk` and `web`.

## Quick start

Python 3.10 or newer. Run everything from the repository root.

```bash
pip install -r requirements.txt
python scripts/verify.py
```

`verify.py` runs every offline step below and prints PASS or FAIL for each. It takes about a minute and needs no packet
capture, admin rights or API key. The QoS check runs on Windows only.

## Results

312 windows of 5 seconds from 9 captures (3 per app). Test windows always come from captures the model has not seen.

```bash
python -m src.evaluate_window
```

| All 27 ways to hold out one capture per app | mean | std | min | max |
|---|---|---|---|---|
| accuracy, each window | 0.780 | 0.056 | 0.698 | 0.876 |
| accuracy, averaged over the last 3 windows | 0.855 | 0.072 | 0.736 | 0.981 |
| always guessing the most common app | 0.346 | | | |

Web is recognised best (95% of its windows). Most mistakes are between YouTube (64%) and KakaoTalk (74%).
The 0.825 in the Week 10 record is one of these 27 splits.
Measured with scikit-learn 1.7.2; other versions can differ slightly (1.10.0 gives a mean of 0.778).

Live test on 2026-11-22, with a PC and sessions not used in training: YouTube 19/36 windows correct, web 34/35.
A background download started during both sessions. Details: [docs/week10_demo_record.md](docs/week10_demo_record.md).

## Train the model

The features of our captures are in `data/full_features.csv`, so the model can be rebuilt without the raw captures.

```bash
python -m src.train_window --data data/full_features.csv --model models/window_model.joblib
```

A trained model is already in `models/`. Model files only work with the scikit-learn version that saved them, so
`src.live_predict` retrains it from `data/full_features.csv` at startup when your version differs. This takes a few
seconds. Run the command above once to save a model for your version.

## Predict

Live capture. On Windows, install [Npcap](https://npcap.com) first; on macOS and Linux, run with `sudo`.
If capture is denied on Windows, use an administrator terminal.

```bash
python -m src.live_predict --model models/window_model.joblib --iface "Wi-Fi" --log demo/team9-predictions.csv
```

Replay a capture file instead:

```bash
python -m src.live_predict --model models/window_model.joblib --pcap some_capture.pcapng
```

Windows with fewer than 5 packets are shown as `idle`. Example logs are in `demo/`.

## Dashboard

Open [classroom-demo/team9-demo.html](classroom-demo/team9-demo.html) in Chrome or Edge. It works offline.

1. Click **재생** (Play) to replay the built-in sample, or **CSV 열기** (Open CSV) to load a prediction log such as
   `demo/live_youtube.csv`.
2. The page shows the current app, traffic over time, and each app's share of bytes over the last 12 windows.
   Upload and download are drawn separately when the log has `send_bytes` and `recv_bytes`.

The dashboard replays saved logs. Its latency panel is a simulation: on a modeled 10 Mbps link at 115% load it shows
190 ms with QoS off and 24 ms with QoS on. We have not measured real latency.

## QoS proposal (Windows)

When two predictions in a row name the same app, the script proposes a policy: DSCP 46 for games and KakaoTalk, a 5 Mbps
outbound cap for a YouTube test process, and the default for everything else. This command only shows the proposal:

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\classroom-demo\team9-qos.ps1 -PredictionCsv .\classroom-demo\example-predictions.csv
```

The `game` rows in the example are sample data; the trained model does not predict `game`. `Apply`, `Status` and `Clear`
need an administrator terminal. See the [Korean guide](classroom-demo/team9-classroom-guide-ko.md).

## Usage report and anomaly alert (LLM)

Both modules run in mock mode by default: they use fixed templates and call no API.

```bash
python -m llm_report.cli ingest --csv demo/live_youtube.csv
python -m llm_report.cli query --query "오늘 유튜브 얼마나 썼어?" --user-id 1
python -m llm_anomaly.cli --csv data/full_features.csv --show-all
```

- **`llm_report`** stores predictions in SQLite, then answers questions and summarizes a period (`summarize --user-id 1
  --period-start 2026-11-26T00:00:00 --period-end 2026-11-28T23:59:59`). Importing the same file for the same date
  replaces the earlier rows.
- **`llm_anomaly`** picks candidates with rules (high volume, late-night traffic, large uploads, low confidence, unknown
  app, unseen server), then asks the LLM to review up to 5 of them (`--limit`). Its verdict is advice, not a security decision.

Use both during prediction:

```bash
python -m src.live_predict --model models/window_model.joblib --iface "Wi-Fi" --save-db --anomaly-alert
```

To use a real LLM through OpenRouter, set these in your terminal session (PowerShell shown). Calls may cost money and
send usage totals or anomaly candidates to OpenRouter. Never commit a key.

```powershell
$Env:OPENROUTER_API_KEY = Read-Host "OpenRouter API key"
$Env:LLM_PROVIDER = "openrouter"
$Env:OPENROUTER_MODEL = "openai/gpt-4o-mini"
$Env:ENABLE_MOCK_LLM = "false"
```

## Collect your own data

Use one app at a time and close other programs: the features count all traffic of the PC.

```bash
python -m src.capture --label youtube --duration 180 --iface "Wi-Fi"
python -m src.window_features --raw data/raw --out data/full_features.csv
```

Captures are saved in `data/raw/<app>/`. They can contain private data, so they are not in this repository.

## Flow-based pipeline (first version)

Classifies each connection separately with about 40 features. The included test data is synthetic and easy to separate,
so its 100% accuracy says nothing about real traffic.

```bash
python scripts/make_synthetic.py --out data/synthetic
python -m src.features --raw data/synthetic --out data/synthetic_features.csv
python -m src.train --data data/synthetic_features.csv --model models/synthetic.joblib
```

`src.train` also accepts `--no-port` to ignore port numbers. `src.live_demo` runs a flow model on live traffic.

## Limits

- Nine captures from one day and three apps: accuracy on other networks and apps is unknown.
- All traffic of the PC is counted together, so a background download changes the prediction.
- Windows QoS policies have not been tested against real latency or packet loss.

## Team

| Role | Member |
|---|---|
| P1 (Leader) | 조대현 |
| P2 | 윤한음 |
| P3 | ZHANG ZHAOJU |
| P4 | 이상규 |

[Team document](https://docs.google.com/document/d/12SZTmh0J75AUXhv_bg8-aJhIH3VihcRrUMHkwFEd0nI/edit)

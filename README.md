# Real-Time Anomaly Detection & Root-Cause Analysis

A live system monitor that learns what "normal" looks like on your machine, flags unusual behaviour with an Isolation Forest, and points to the metric that caused it. It streams to a browser dashboard over WebSockets, and includes a disk analyser and an LLM assistant you can ask about system state in plain language.

> Code accompanying the paper *Automated Monitoring of System Resources and Performance Using AI-Based Anomaly Detection* (IEEE, under review; L.S. Pragun et al.).

![Dashboard](docs/screenshot.png)

## How it works

```
psutil, every 1 s ──▶ 6-feature vector ──▶ Isolation Forest ──▶ root-cause analysis ──▶ Socket.IO ──▶ dashboard
                      CPU %, memory %,      (trained on the       (z-scores vs baseline,
                      net ↑/↓, disk R/W     first 50 samples)      I/O thresholds)
```

- **Collect.** `monitor.py` samples CPU, memory, network and disk I/O once a second with `psutil`, plus the top processes by CPU.
- **Learn a baseline.** `anomaly_detector.py` keeps the first 50 samples (about 50 seconds), trains an Isolation Forest on the six features, and records the mean and standard deviation of CPU and memory.
- **Detect.** Every new sample is scored by the model. Samples it classifies as outliers become anomalies, with their anomaly score.
- **Explain.** Root-cause analysis names the likely cause: a z-score above 2.5 against the baseline for CPU and memory, and fixed thresholds for network (> 10 MB/s) and disk (> 50 MB/s).
- **Stream.** `app.py` runs the loop in a background thread and pushes each update (metrics, model state, the last 10 anomalies) to the browser over Socket.IO. Charts are drawn with Chart.js.

## Disk analyser

`disk_analyzer.py` scans the filesystem in the background, stores a snapshot, and diffs it against the previous scan, skipping directories that haven't changed. Each directory gets an impact score:

```
impact = 0.5 × size change + 0.3 × recent modifications + 0.2 × total size      (each normalised to 0–1)
```

The dashboard shows the highest-impact, fastest-growing and most-active directories, with a drill-down treemap and storage breakdown chart.

![Disk Analyser](docs/disk-analyzer.png)

## LLM assistant & top processes

The chat panel sends your question together with the current system context to an LLM through the Groq API, so you can ask things like "why is my CPU high right now?" Voice input uses the browser's Web Speech API, and built-in dashboard commands (like theme switching and start/stop monitoring) run locally. Below the metric cards, the **Top Processes** view tracks active processes alongside their executable/script paths.

![Top Processes and AI Assistant](docs/processes-chatbot.png)

## Tech stack

Python · Flask · Flask-SocketIO · psutil · scikit-learn · NumPy · pandas · Chart.js · Groq API

## Results

Evaluation reported in the paper (Ubuntu 22.04 LTS, Intel Core i5, 16 GB RAM, 512 GB SSD; `stress-ng` spike injection and mixed compilation/video-encoding/network workloads, averaged over 5 runs):

| Metric | Measured Value |
| --- | --- |
| Anomaly Detection Recall | 97.0% (97 / 100 injected spikes) |
| False Positive Rate | 4.2% |
| Mean Detection Latency | 1.8 s |
| Root-Cause Attribution Accuracy | 96.9% (94 / 97 detected anomalies) |
| Monitor CPU Overhead | < 1.2% avg |
| Monitor Memory Overhead | ~48 MB RSS |

*(Note: the paper's benchmark configuration used `N = 500`, `contamination = 0.05`, and a 2 s sampling interval; the local defaults in this repo are `learning_period = 30`, `contamination = 0.1`, and 1 s.)*

## Run it locally

```bash
git clone https://github.com/pragunls/Anomaly-Detection-System.git
cd Anomaly-Detection-System
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export GROQ_API_KEY=your_key_here   # only needed for the chat panel
python app.py
```

Open `http://localhost:5000`, click **Start Monitoring**, and give it about 30 seconds (`learning_period=30`) to learn your baseline.
To test anomaly detection and root-cause attribution, run `stress_workload.py` in another terminal to spike CPU and memory:

```bash
python stress_workload.py 45 180   # duration (s), memory per worker (MB)
```

## Project structure

```
app.py               Flask + Socket.IO server, monitoring loop, REST endpoints
monitor.py           Metric collection with psutil (metrics + top processes/paths)
anomaly_detector.py  Isolation Forest detection and z-score root-cause analysis
disk_analyzer.py     Snapshot-diffing disk scanner and impact scoring
stress_workload.py   CPU + memory stress script used to test anomaly detection
templates/           Dashboard page
static/              Dashboard, chat, disk manager and treemap scripts; styles
docs/                Dashboard, disk analyser, and chatbot screenshots
```

## API

| Endpoint | Purpose |
| --- | --- |
| `GET /api/stats` | Current metrics, model state, baseline, anomaly count |
| `POST /api/chat` | LLM answer for `{message, context}` |
| `POST /api/disk/scan` | Start a background filesystem scan |
| `GET /api/disk/root-cause` | Top 5 directories by impact score, with severity |
| `GET /api/disk/growing` · `/active` · `/treemap` · `/drives` · `/performance` | Other disk views |

Socket.IO: the client emits `start_monitoring` / `stop_monitoring`; the server emits `update` every second.

## Limitations and next steps

- **One-time training.** The model is trained once on the first 50 samples. A baseline learned during unusual load stays wrong. Next: retrain periodically on a rolling window.
- **Partial attribution.** Z-scores cover CPU and memory only; network and disk use fixed thresholds. Next: z-scores (or per-feature attribution) for all six features.
- **Alert rate.** `contamination=0.1` sets the threshold so about 10% of baseline samples count as outliers, which can mean frequent alerts under normal load. Next: tune it against labelled incidents.
- **Single machine, in memory.** Anomaly history isn't persisted. Next: store it and add alert notifications.

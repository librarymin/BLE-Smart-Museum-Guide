# BLE Smart Museum Guide

A proximity-aware exhibition guidance prototype independently implemented by Jaemin Seo (Librarymin), October–November 2026. Originally developed as part of university IoT coursework.

**Developer:** Jaemin Seo (Librarymin)

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![Bluetooth LE](https://img.shields.io/badge/Bluetooth%20LE-0082FC?style=flat-square&logo=bluetooth&logoColor=white)
![Windows](https://img.shields.io/badge/Windows%2011-0078D4?style=flat-square)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=flat-square&logo=javascript&logoColor=black)

## Overview

The prototype uses an Android smartphone as an exhibit beacon and a Bluetooth-enabled PC as a visitor-side receiver. It detects BLE advertisements with a matching service UUID and displays exhibit information based on RSSI-derived proximity. A local web dashboard visualizes signal strength and compares two state-detection strategies using the same input.

The repository also includes a separate GATT exercise that reads and writes a virtual one-byte device state on the smartphone. GATT connectivity is not required for the advertisement-based museum guide.

## Main features

- BLE advertising and scanning with service UUID filtering and single-target selection.
- Local web dashboard showing live RSSI, rolling averages, and proximity states.
- Raw-threshold baseline versus moving-average, hysteresis, and dwell-time detection.
- Near/far RSSI calibration with median-based threshold suggestions.
- Automatic signal-loss handling and state reset after missing callbacks.
- CSV experiment logging, configuration snapshots, and HTML report generation.
- Clearly labeled synthetic demo mode, reproducible without Bluetooth hardware.
- Separate GATT read/write exercise with repeated verification.

## Architecture

```mermaid
flowchart LR
    A[Android phone / nRF Connect] -->|BLE advertisement| B[PC / Bleak scanner]
    B --> C[RSSI state engine]
    C --> D[Raw threshold]
    C --> E[Moving average + hysteresis + dwell time]
    D --> F[Local web dashboard]
    E --> F
    C --> G[CSV and JSON logs]
    G --> H[HTML report]
    S[Synthetic RSSI generator] -. Demo input .-> C
```

## Proximity detection

| Parameter | Baseline | Improved |
|---|---|---|
| Input | Raw RSSI | Mean of last 5 received samples |
| Entry | RSSI ≥ -65 dBm | Mean ≥ -62 dBm |
| Exit | RSSI < -65 dBm | Mean ≤ -70 dBm |
| Dwell time | None | 1 second |
| No reception | LOST after 5 seconds | LOST after 5 seconds; clear sample history |

These are the original default values, not universally optimal thresholds. The dashboard supports calibration and changing the configuration. Hysteresis retains the previous state between the entry and exit thresholds.

## Verification

The deterministic synthetic test first feeds -50 dBm for 4 seconds, then alternates -66 and -64 dBm every 0.1 seconds for 30 seconds.

| Synthetic metric | Baseline | Improved |
|---|---:|---:|
| NEAR/FAR transitions in the boundary segment | 300 | 0 |
| State after signal timeout | LOST | LOST |

The original five state-engine unit tests and the synthetic dashboard/CSV/report smoke test passed when preparing this repository. The synthetic result can be reproduced with the commands below and is recorded in [docs/synthetic-verification.json](docs/synthetic-verification.json).

**Important:** The transition counts are for a controlled synthetic input, not a measured real-world accuracy improvement. Real BLE behavior depends on radio hardware, obstacles, orientation, and advertising conditions. This repository does not implement precise distance estimation, multi-exhibit navigation, or a production visitor mobile app.

## Quick start

### 1. Preview without BLE hardware

Python 3.11+ recommended. The synthetic preview and logic tests use the Python standard library; Bleak is imported only in live scanning mode.

```bash
python app.py --demo --port 8767
```

Open <http://127.0.0.1:8767>. The dashboard is labeled as synthetic. Stop the server with Ctrl+C.

```bash
python -m unittest -v
python verify_simulation.py
```

### 2. Run with actual BLE advertisements

The original setup targets Windows 11, an Android smartphone (Galaxy S26 Ultra in the course setup), and nRF Connect for Mobile.

1. Run `01_install.bat` to create the virtual environment and install dependencies.
2. Configure an advertisement on the smartphone with the **128-bit service UUID** below, then start advertising.
3. Run `02_run_exhibit.bat` and open <http://127.0.0.1:8766>.
4. Use the near/far calibration controls before collecting data. Keep the chosen settings fixed during each comparative experiment.

```text
7a1e0001-1234-5678-9abc-def012345678
```

See [README_KO.md](README_KO.md) for the Korean lab instructions and [GUIDE.html](GUIDE.html) for the local setup guide. Live BLE hardware operation was not independently retested while packaging this repository.

### 3. Generate a report

The application stores live and synthetic runs in separate subdirectories under `results/`. Each run includes samples, events, configuration, and summary files.

```powershell
.\.venv\Scripts\python.exe report.py "results\REAL_BLE\YOUR_RUN_FOLDER"
```

Open the generated `report.html`. BLE device addresses may appear in raw logs; review them before sharing logs publicly.

### 4. GATT read/write exercise

Run `03_run_gatt.bat` after installing dependencies. Configure the phone with the service and characteristic UUIDs described in [gatt/README_ko.md](gatt/README_ko.md). This is a separate experiment on a simulated one-byte device state, not a physical actuator.

## Repository structure

```text
app.py                  BLE scanner, calibration, logging, local HTTP server
core.py                 RSSI configuration and state-detection engine
web/index.html          Local dashboard
report.py               CSV-to-HTML report
test_core.py            State-engine unit tests
verify_simulation.py    Deterministic synthetic verification
gatt/                   Separate GATT read/write experiment
docs/                   Reproducible synthetic verification record
README_KO.md             Original Korean lab instructions
GUIDE.html              Original setup guide
01_install.bat ...      Original Windows launch scripts
```

## Project contribution

Implemented the complete software prototype, including BLE reception, proximity detection, signal-stabilization comparison, web interface, calibration, data logging, and experiment reporting.

The software implementation was completed by Jaemin Seo (Librarymin). The project originated in university IoT coursework.

## References

- [Bleak scanner documentation](https://bleak.readthedocs.io/en/latest/api/scanner.html)
- [Bleak client documentation](https://bleak.readthedocs.io/en/latest/api/client.html)
- [nRF Connect for Mobile documentation](https://github.com/nordicsemi/Android-nRF-Connect/blob/main/documentation/README.md)

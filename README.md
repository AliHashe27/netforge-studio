# NetForge Studio — Intelligent Cisco Network Automation & Predictive Platform

> **Version:** 1.3.0  
> **Target Devices:** Cisco IOS / IOS-XE Routers, L2/L3 Switches, and End Devices (PCs, Laptops, Servers)  
> **Architecture:** FastAPI + SQLAlchemy + Multimodal Gemini Vision + Native Cisco `.pkt` / `.gns3` Export

---

## Overview & Key Features

**NetForge Studio** is an end-to-end network engineering workbench combining a Packet Tracer-style interactive topology studio, multimodal AI architecture generation, automated Cisco IOS configuration management, compliance auditing, and statistical failure prediction:

1. **Interactive Topology Studio & CAD Canvas:**
   - Drag-and-drop Cisco routers, L2/L3 switches, PCs, laptops, and servers with Light/Dark CAD themes.
   - Zero-overlap perimeter port anchors, parallel cable offsets, 26-zone campus floorplan layout, collision resolution, and animated Simple PDU Ping + Tabbed Device CLI simulation.
2. **Multimodal Gemini Vision & CCIE Deterministic Architect:**
   - Upload or paste a campus floorplan/network diagram image, or describe a topology in natural language, to stream real-time blueprint synthesis into live devices, links, room zones, and IOS/PC configs.
   - Automatic multi-key pooling (`GEMINI_API_KEYS`), model fallback chain, and a zero-defect deterministic CCIE floorplan fallback engine.
3. **One-Click Native Export (`.pkt`, `.gns3`, `PT Kit .zip`):**
   - **Direct `.pkt` Binary Export (`/api/export/pkt`):** Generates native Cisco Packet Tracer files (`netforge_topology.pkt`) via `packet-tracer-pkt-format` (`pkt_core`) with automatic `2960-24TT` aggregation switches for high-fanout routers, `no shutdown` on all wired ports, `1.4x` spacious coordinates, `<RECTANGLES>`/`<NOTES>` room zones, and PT `9.0.0.0810` compatibility.
   - **GNS3 Project Export (`/api/export/gns3`):** Exports a ready-to-import `topology.gns3` JSON project.
   - **Packet Tracer Deployment Kit (`/api/export/packet-tracer`):** Exports `cisco_packet_tracer_kit.zip` with `README_PACKET_TRACER.txt`, per-device `.cfg`/`.txt` configs, and an all-in-one CLI script.
4. **Configuration Automation, Drift Detection & Compliance:**
   - 18 Jinja2 Cisco IOS/PC templates under `templates/` with safe pre-deployment backups and audit logging.
   - Golden config comparison with dynamic-line normalization and automated policy checks (`SSH_V2_ENFORCEMENT`, `NTP_CENTRAL_SYNC`, `NO_DEFAULT_SNMP_PUBLIC`, `MANAGEMENT_VLAN_100`).
5. **Predictive Health & Z-Score Anomaly Detection:**
   - Rule-based thresholds, rolling Z-score statistical anomaly detection, and explainable 0–100 risk scoring.
6. **Built-in 10-Device Cisco SSH Lab Simulator:**
   - `scripts/cisco_lab_simulator.py` (`MockLabCluster`) simulates `R1`, `R2`, and `SW1`–`SW8` on `127.0.0.1:2201–2228` for local SSH automation and testing without external hardware.

---

## Tech Stack

- **Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic v2 (`pydantic-settings`), SQLAlchemy 2.0 (SQLite `platform.db` by default)
- **Network & Export:** Paramiko, Netmiko, NAPALM, Jinja2, `ciscoconfparse`, `packet-tracer-pkt-format>=0.4.1` (`pkt_core`)
- **AI & Analytics:** Google Gemini REST API (`httpx`), NumPy, Pandas, scikit-learn
- **Frontend:** Vanilla JS (`canvas.js`, `copilot.js`, `gemini.js`, `core.js`), Tailwind CSS, Chart.js, SVG CAD renderer

---

## Directory Layout

```text
network-automation-platform-dev/
├── backend/
│   └── app/
│       ├── api/            # REST & SSE endpoints (endpoints.py)
│       ├── core/           # Config settings, SQLAlchemy DB, JWT security
│       ├── main.py         # FastAPI app, lifespan simulator, DB seeding
│       ├── models/         # SQLAlchemy ORM models (models.py)
│       ├── network/        # SSH/Netmiko connector helpers
│       ├── schemas/        # Pydantic v2 request/response schemas (schemas.py)
│       ├── services/       # Export, Gemini AI, Topology, Config, Drift, Compliance, Predictive
│       └── static/         # Workbench SPA (index.html, js/, css/)
├── configs/                # Saved configuration snapshots
├── docs/                   # Detailed technical documentation
├── labs/
│   ├── bootstrap_configs/  # Initial R1, R2, SW1–SW8 Cisco IOS configs
│   ├── eve-ng/             # EVE-NG topology definition
│   └── gns3/               # GNS3 lab assets
├── scripts/
│   ├── cisco_lab_simulator.py
│   └── verify_lab_connectivity.py
├── templates/              # 18 Jinja2 Cisco IOS & PC configuration templates
├── tests/                  # Pytest suite (56 tests across 5 modules)
├── requirements.txt
├── run.py                  # Launcher (port 8000 + browser open)
├── run.bat / run.ps1
└── README.md
```

---

## Environment Setup (`.env`)

Create a `.env` file in the repository root (loaded automatically by `backend/app/core/config.py`):

```ini
# Database & Security
DATABASE_URL=sqlite:///./platform.db
SECRET_KEY=change-this-secret-key

# Lab Mode: "simulated" launches MockLabCluster on ports 2201-2228; "live" connects to real devices
LAB_MODE=simulated

# Gemini AI Architect (supports single key or comma-separated multi-key pooling)
GEMINI_API_KEY=your_primary_gemini_api_key
GEMINI_API_KEYS=key1,key2,key3
GEMINI_MODEL=gemini-3-flash-preview
```

> **Multi-Key Pooling:** `GEMINI_API_KEYS` accepts a comma-separated list of API keys. `gemini_service.py` rotates through pooled keys automatically on rate-limit (`429`) or transient errors, and you can also manage keys from the UI via **Set API Key**.

---

## Quickstart

Activate the virtual environment and start Uvicorn on port `8001`:

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn backend.app.main:app --host 0.0.0.0 --port 8001
```

Or use the convenience launcher (runs on port `8000` and opens the browser):

```powershell
.\.venv\Scripts\python.exe run.py
```

### Access URLs & Default Credentials

- **Workbench UI:** `http://127.0.0.1:8001/`
- **Swagger UI:** `http://127.0.0.1:8001/docs`
- **ReDoc:** `http://127.0.0.1:8001/redoc`

Default seeded users (password `cisco123` for all):
- **Admin:** `admin` (`admin`)
- **Network Engineer:** `engineer` (`network_engineer`)
- **Viewer:** `viewer` (`viewer`)

---

## Automated Testing

Run the full pytest suite from the repository root:

```powershell
$env:PYTHONPATH = "."
.\.venv\Scripts\python.exe -m pytest -v tests
```

Test modules in `tests/`:
- `tests/test_phase1_reachability.py` — Bootstrap configs, EVE-NG topology, TCP & SSH simulator checks
- `tests/test_platform_integration.py` — Auth, devices, templates, drift, compliance, predictive risk, audit APIs
- `tests/test_topology_simulation.py` — Canvas links, validation, ping PDU, and device CLI simulation
- `tests/test_gemini_architect.py` — Gemini Vision parsing, 23-room floorplan zone bounds, streaming fallback
- `tests/test_pkt_export.py` — `.pkt` round-trip encoding/decoding, high-fanout aggregation, `9.0.0.0810` version, `<RECTANGLES>`/`<NOTES>` zones, and `GET /api/export/pkt`

---

## Documentation Index

- [Architecture & Export Engines](docs/ARCHITECTURE_AND_EXPORT.md) — System architecture, Mermaid diagram, SQLAlchemy models, Cisco Lab Simulator, and `.pkt` / `.gns3` / `PT Kit` export internals.
- [REST API & AI Architect](docs/API_AND_AI_ARCHITECT.md) — Complete REST & SSE endpoint reference, Gemini Vision pipeline, and CCIE deterministic engine.
- [Frontend Workbench](docs/FRONTEND_WORKBENCH.md) — UI tabs, SVG CAD canvas engine (`canvas.js`), and AI Copilot (`copilot.js`).

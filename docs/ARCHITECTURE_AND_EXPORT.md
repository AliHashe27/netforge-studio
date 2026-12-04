# System Architecture & Export Engines

This document covers the backend architecture, SQLAlchemy database models, built-in Cisco SSH Lab Simulator, and topology export engines in **NetForge Studio**.

---

## 1. System Architecture

`backend/app/main.py` initializes the FastAPI application (`app`), seeds default users and compliance rules via `seed_database(include_sample_topology=False)` in the `lifespan` context manager, optionally starts `MockLabCluster` when `settings.LAB_MODE == "simulated"`, mounts `/static`, and includes `api_router` under `/api`.

```mermaid
flowchart TD
    UI["Frontend Workbench<br/>(index.html, canvas.js, copilot.js, core.js)"] -->|REST & SSE /api/*| API["FastAPI Router<br/>(backend/app/api/endpoints.py)"]

    API --> TOPO["Topology Service<br/>(topology_service.py)"]
    API --> GEM["Gemini AI Architect<br/>(gemini_service.py)"]
    API --> EXP["Export Service<br/>(export_service.py)"]
    API --> CFG["Config, Drift, Compliance & Predictive<br/>(config_service.py, drift_service.py,<br/>compliance_service.py, predictive_service.py)"]

    TOPO --> DB[("SQLite / SQLAlchemy<br/>platform.db")]
    GEM --> DB
    EXP --> DB
    CFG --> DB

    GEM -->|HTTPS REST| GAPI["Google Gemini API<br/>(Multi-Key Pool)"]
    EXP -->|pkt_core.Lab + encode_bytes| PKT[".pkt Binary<br/>(PT 9.0.0.0810)"]
    EXP -->|JSON / Zip| GNS[".gns3 & PT Kit .zip"]

    CFG -->|SSH / Netmiko| SIM["MockLabCluster<br/>(scripts/cisco_lab_simulator.py)<br/>127.0.0.1:2201-2228"]
```

---

## 2. Database Models (`backend/app/models/models.py`)

All persistence is defined with SQLAlchemy ORM models bound to `Base` (`backend/app/core/database.py`):

| Model | Table | Key Columns & Purpose |
| :--- | :--- | :--- |
| `User` | `users` | `username`, `hashed_password`, `role` (`admin`, `network_engineer`, `viewer`), `full_name`, `is_active` |
| `Device` | `devices` | `name`, `ip`, `port`, `role`, `platform`, `group_name`, `status`, `device_type` (`router`, `switch`, `l3_switch`, `pc`, `laptop`, `server`), `config_options` (JSON), `canvas_x`, `canvas_y` |
| `ConfigBackup` | `config_backups` | `device_id`, `timestamp`, `filename`, `commit_hash`, `config_text` |
| `GoldenConfig` | `golden_configurations` | `device_id`, `group_name`, `version`, `approved_by`, `approved_at`, `config_text` |
| `DriftEvent` | `drift_events` | `device_id`, `detected_at`, `severity`, `diff_text`, `added_lines`, `removed_lines`, `status` |
| `ComplianceRule` | `compliance_rules` | `name`, `category`, `expected_pattern`, `severity`, `description` |
| `ComplianceResult` | `compliance_results` | `device_id`, `rule_id`, `status` (`PASS`, `FAIL`, `WARNING`, `NOT_APPLICABLE`), `details`, `checked_at` |
| `TelemetryMetric` | `telemetry_metrics` | `device_id`, `timestamp`, `cpu_util`, `memory_util`, `interface_errors`, `packet_drops`, `latency_ms` |
| `AnomalyEvent` | `anomaly_events` | `device_id`, `timestamp`, `metric_name`, `value`, `baseline_mean`, `z_score`, `severity`, `message` |
| `RiskPrediction` | `risk_predictions` | `device_id`, `timestamp`, `risk_score` (0–100), `risk_level`, `confidence`, `factors` (JSON), `recommendation` |
| `AuditLog` | `audit_logs` | `user_name`, `action`, `target`, `result`, `timestamp`, `details` |
| `TopologyLink` | `topology_links` | `source_device_id`, `source_port`, `target_device_id`, `target_port`, `cable_type`, `status`, `error_reason`, `link_speed` |
| `TopologyZone` | `topology_zones` | `label`, `x`, `y`, `w`, `h`, `color` |

---

## 3. Cisco Lab Simulator (`scripts/cisco_lab_simulator.py`)

When `settings.LAB_MODE == "simulated"`, `MockLabCluster` launches 10 daemon threads (`run_device_server`), each listening on `127.0.0.1` for an emulated Cisco IOS/IOS-XE device defined in `LAB_DEVICES`:

| Device | Port | Role | Simulated Management IP |
| :--- | :--- | :--- | :--- |
| `R1`, `R2` | `2201`, `2202` | Core / Core-Edge Router | `192.168.100.11`, `192.168.100.12` |
| `SW1`, `SW2` | `2211`, `2212` | Distribution Switch A / B | `192.168.100.21`, `192.168.100.22` |
| `SW3`–`SW8` | `2223`–`2228` | Access Switches | `192.168.100.23`–`192.168.100.28` |

Key implementation details:
- **`CiscoSSHInterface` (`paramiko.ServerInterface`):** Authenticates `admin` / `cisco123` and supports both direct `exec` and interactive `shell` (Netmiko) modes.
- **`get_command_output(hostname, cmd)`:** Returns realistic IOS outputs for `show version`, `show ip interface brief`, `show processes cpu`, `show running-config` (backed by `labs/bootstrap_configs/<hostname>.cfg`), and `terminal length 0`.
- **Disconnect Hardening:** `handle_client` wraps Paramiko `Transport` initialization, channel accept, and `send`/`recv`/`close` calls in `try/except (ConnectionResetError, ConnectionAbortedError, SSHException, OSError)` blocks and sets `paramiko` / `paramiko.transport` logger levels to `CRITICAL` so abrupt client disconnects never emit tracebacks or crash server threads.

---

## 4. Export Engines (`backend/app/services/export_service.py`)

### 4.1 Native Cisco Packet Tracer `.pkt` Export (`generate_packet_tracer_pkt`)

Exposed via `GET /api/export/pkt` (`export_packet_tracer_pkt` in `backend/app/api/endpoints.py`), returning `netforge_topology.pkt` (`media_type="application/octet-stream"`).

Built on `packet-tracer-pkt-format>=0.4.1` (`pkt_core.Lab` and `pkt_core.encode_bytes`):

1. **Workspace Initialization & Model Mapping:**
   - Calls `Lab()` and `lab.prune_seed_devices()` to start from a clean workspace.
   - Maps normalized device types (`_PT_MODEL_MAP`) to Packet Tracer hardware models:
     - `router` → `2911` (with `HWIC-2T` installed in `bay=0` if serial links are present)
     - `l3_switch` → `3560-24PS`
     - `switch` → `2960-24TT`
     - `pc` → `PC-PT`
     - `laptop` → `Laptop-PT`
     - `server` → `Server-PT`
2. **Automatic Aggregation Switches for High-Fanout Routers:**
   - Because a Cisco `2911` has 3 built-in GigabitEthernet ports (`GigabitEthernet0/0`–`0/2`), any router with `> 3` Ethernet links automatically receives a `2960-24TT` aggregation switch (`SW-<name>-AGG`, placed at `y + 95`).
   - Router-to-router WAN links stay directly on the router, while downstream switch/server/PC links connect to `SW-<name>-AGG`'s `FastEthernet0/1`–`24` / `GigabitEthernet0/2` (with overflow switch chaining if `> 25` downstream links exist).
3. **Port Resolution & `no shutdown` Enforcement:**
   - `_resolve_pt_port()` maps platform port names to valid, unused Packet Tracer ports per model (`_PT_MODEL_PORTS`), handling `GigabitEthernet`/`FastEthernet`/`Serial` aliases cleanly.
   - `_ensure_connected_ports_no_shutdown()` appends `interface <exact_PT_port>` + `no shutdown` (and `switchport mode trunk` on aggregation uplinks) to `<ENGINE><RUNNINGCONFIG>` for every wired port on routers and switches so all link triangles come up green.
4. **End-Device IP / DHCP Settings:**
   - For `pc`, `laptop`, and `server`, static `ip`, `subnet_mask`, and `default_gateway` are written via `pc_ip=(ip, mask, gw)`, or `PORT_DHCP_ENABLE` is set to `"true"` when `is_dhcp` is enabled.
5. **Spacious Coordinates & Room Zones (`<RECTANGLES>` + `<NOTES>`):**
   - Device coordinates `(canvas_x, canvas_y)` and zone bounds `(x, y, w, h)` are scaled by `1.4x` (`max(20, int(coord * 1.4))`) so Packet Tracer port labels do not overlap device names.
   - `_add_zones_to_lab(lab, zones)` renders each `TopologyZone` as a `<RECTANGLE>` inside `<RECTANGLES>` (with `COLOR`, `FILL_COLOR`, `FILL_FLAG`, `RECTCLUSTERID=1-1`, `Z_ORDER`, and `LABELTEXT`) plus a matching `<NOTE>` inside `<NOTES>`.
6. **Version Header Compatibility:**
   - Rewrites `<VERSION>` from `9.0.1.0858` to `9.0.0.0810` before `encode_bytes(xml_bytes, "pkt")` so exported `.pkt` files open directly on Cisco Packet Tracer `9.0.0.0810+`.

### 4.2 GNS3 Project Export (`generate_gns3_project`)

Exposed via `GET /api/export/gns3` (`export_gns3` in `backend/app/api/endpoints.py`), returning `topology.gns3`:
- Maps routers to `c7200`, end devices (`pc`, `laptop`, `server`) to `vpcs`, and switches to `ethernet_switch`.
- Embeds per-device `startup_config` (generated by `generate_device_config_by_type`, preserving `full_cli_config` if present) and ethernet/serial `links`.

### 4.3 Packet Tracer Deployment Kit `.zip` (`generate_packet_tracer_bundle`)

Exposed via `GET /api/export/packet-tracer` (`export_packet_tracer` in `backend/app/api/endpoints.py`), returning `cisco_packet_tracer_kit.zip`:
- Includes `README_PACKET_TRACER.txt` (step-by-step import guide and physical wiring table), `configs/<device>.cfg` or `.txt` for every device, and `PACKET_TRACER_ALL_DEVICES_CONFIG.txt`.

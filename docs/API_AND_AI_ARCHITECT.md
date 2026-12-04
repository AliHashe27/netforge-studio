# NetForge Studio — REST/SSE API & Multimodal Gemini AI Architect

All REST and Server-Sent Events (SSE) endpoints are mounted under `settings.API_PREFIX` (`/api`) via `backend/app/api/endpoints.py` (`api_router` in `backend/app/main.py`).

Protected endpoints use OAuth2 Bearer JWT authentication (`get_current_user` / `require_role(["admin", "network_engineer"])`).

---

## 1. Complete REST & SSE API Reference

### 1.1 Authentication
| Method | Path | Auth | Request / Response | Description |
|---|---|---|---|---|
| `POST` | `/api/auth/login` | Public | Form (`username`, `password`) -> `Token` (`access_token`, `token_type`, `username`, `role`) | Verifies user credentials, returns JWT access token, and logs `LOGIN` action. |
| `GET` | `/api/auth/me` | Bearer | -> `UserOut` (`id`, `username`, `role`, `full_name`, `is_active`) | Returns the authenticated user profile. |

---

### 1.2 Devices & Configurations
| Method | Path | Auth | Request / Response | Description |
|---|---|---|---|---|
| `GET` | `/api/devices` | Public | -> `List[DeviceOut]` | Lists all devices stored in the workspace database. |
| `GET` | `/api/devices/{device_id}` | Public | -> `DeviceOut` | Fetches a single device by ID (`404` if missing). |
| `POST` | `/api/devices/{device_id}/test` | Bearer | -> `{device_name, reachable, latency_ms, message}` | Tests live SSH/TCP reachability via `test_device_connection()`, updates `status` & `last_seen`. |
| `GET` | `/api/devices/{device_id}/config` | Public | -> `{device_name, device_type, ip, options, running_config}` | Returns rendered Cisco IOS or endpoint config (`generate_device_config_by_type` or `get_device_running_config`). |
| `POST` | `/api/devices/custom` | `admin`, `network_engineer` | JSON (`name`, `device_type`, `ip`, `role`, `options`, `canvas_x`, `canvas_y`) | Places a custom device on the canvas and seeds initial `GoldenConfig`, `TelemetryMetric`, and `RiskPrediction`. |
| `PUT` | `/api/devices/{device_id}` | `admin`, `network_engineer` | JSON (`name`, `ip`, `role`, `subnet_mask`, `default_gateway`, `dns_server`, `is_dhcp`, `routing_protocol`, `full_cli_config`) | Updates device IP/config options, versions `GoldenConfig` if CLI updated, and runs `revalidate_all_links()`. |
| `POST` | `/api/devices/{device_id}/cli` | Public | JSON (`{command}`) -> `{device_name, command, output}` | Executes interactive Cisco IOS / VPCS CLI command via `execute_device_cli()`. |
| `DELETE` | `/api/devices/clear-all` | `admin` | -> `{status, message}` | Clears all devices, links, zones, configs, compliance, and telemetry via `clear_workspace_db()`. |
| `DELETE` | `/api/devices/{device_id}` | `admin` | -> `{status, message}` | Deletes a device and cascades its links and compliance results. |
| `POST` | `/api/configurations/generate` | Public | `ConfigGenerateRequest` (`template_name`, `variables`, optional `target_group`, `device_names`) | Renders a Jinja2 configuration template via `render_template()`. |
| `POST` | `/api/configurations/deploy` | `admin`, `network_engineer` | `ConfigDeployRequest` (`device_id`, `config_commands`, `confirm=True`) | Safely deploys configuration with explicit `confirm` guard (`safe_deploy_configuration`). |
| `GET` | `/api/backups` | Public | Query `?device_name=` -> list of backups | Lists up to 50 recent `ConfigBackup` records with short `commit_hash`. |
| `POST` | `/api/backups/{device_id}` | Bearer | -> `{message, filename, commit_hash}` | Triggers a manual configuration backup via `perform_backup()`. |

---

### 1.3 Drift & Compliance
| Method | Path | Auth | Request / Response | Description |
|---|---|---|---|---|
| `GET` | `/api/drift` | Public | -> list of drift events (`id`, `device_id`, `device_name`, `detected_at`, `severity`, `added_lines`, `removed_lines`, `diff_text`, `status`) | Returns configuration drift events ordered newest first. |
| `POST` | `/api/drift/scan` | Bearer | -> `{total_devices_scanned, drift_detected_devices}` | Scans all devices against their Golden Config via `scan_device_drift()`. |
| `GET` | `/api/compliance` | Public | -> list of compliance results (`id`, `device_name`, `rule_name`, `category`, `status`, `details`, `checked_at`) | Lists evaluated compliance rule results across devices. |
| `POST` | `/api/compliance/scan` | Bearer | -> `{message}` | Evaluates all devices against seeded compliance rules via `evaluate_device_compliance()`. |

---

### 1.4 Telemetry, Predictive Risk & Audit Logs
| Method | Path | Auth | Request / Response | Description |
|---|---|---|---|---|
| `GET` | `/api/monitoring/live` | Public | -> list of per-device live telemetry & latest risk score | Aggregates latest `TelemetryMetric` (`cpu_util`, `memory_util`, `interface_errors`, `packet_drops`, `latency_ms`) and `RiskPrediction`. |
| `GET` | `/api/predictions/overview` | Public | -> up to 10 latest `RiskPrediction` entries with `factors` & `reasons` | Returns predictive failure risk scores (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`). |
| `GET` | `/api/anomalies` | Public | -> up to 20 latest `AnomalyEvent` records with `z_score` | Returns statistical Z-score anomalies across telemetry metrics. |
| `POST` | `/api/demo/trigger-incident` | Bearer | -> `{status, device, risk_score, risk_level, reasons, recommendation}` | Simulates progressive CPU & interface error escalation on `SW4` and triggers `analyze_device_telemetry()`. |
| `GET` | `/api/audit-logs` | Public | -> `List[AuditLogOut]` | Returns the 50 most recent `AuditLog` entries. |

---

### 1.5 Topology, Ping & CLI Simulation
| Method | Path | Auth | Request / Response | Description |
|---|---|---|---|---|
| `GET` | `/api/topology` & `/api/topology/canvas` | Public | -> `{nodes, links, zones}` | Returns full interactive canvas state (`get_canvas_topology()`). |
| `POST` | `/api/topology/link` | Bearer | `LinkCreateRequest` (`source_device_id`, `source_port`, `target_device_id`, `target_port`, `cable_type`) | Validates media, port availability, and subnet alignment (`validate_and_create_link()`). |
| `DELETE` | `/api/topology/link/{link_id}` | Bearer | -> `{status, message}` | Removes a link by ID (`delete_link()`). |
| `PUT` | `/api/topology/device-position` | Public | `PositionUpdateRequest` (`device_id`, `x`, `y`) | Persists node `(canvas_x, canvas_y)` coordinates (`update_device_position()`). |
| `POST` | `/api/topology/arrange-zones` | Public | -> `{status, message}` | Runs `_deoverlap_and_align_zones()`, `_snap_devices_into_zones()`, and `_compute_perimeter_slots()` on DB zones/devices. |
| `POST` | `/api/topology/ping` | Bearer | `PingSimulationRequest` (`source_id`, `target_id`) | Simulates end-to-end L2/L3 ICMP Ping PDU (`simulate_ping_pdu()`). |
| `POST` | `/api/topology/load-sample` | `admin`, `network_engineer` | -> `{status, message}` | Clears workspace and seeds the 10-device default Cisco enterprise lab (`seed_database(include_sample_topology=True)`). |

---

### 1.6 Export (`.pkt`, `.gns3`, `PT Kit`)
| Method | Path | Auth | Media Type / Filename | Description |
|---|---|---|---|---|
| `GET` | `/api/export/pkt` | Public | `application/octet-stream` (`netforge_topology.pkt`) | Generates a native Cisco Packet Tracer `.pkt` binary with devices, links, configs, and `<RECTANGLES>`/`<NOTES>` zones via `generate_packet_tracer_pkt()`. |
| `GET` | `/api/export/gns3` | Public | `application/json` (`topology.gns3`) | Exports GNS3 project JSON via `generate_gns3_project()`. |
| `GET` | `/api/export/packet-tracer` | Public | `application/zip` (`cisco_packet_tracer_kit.zip`) | Exports `.zip` bundle containing per-device CLI configs and guide via `generate_packet_tracer_bundle()`. |

---

### 1.7 Gemini AI Network Architect & Streaming Project Studio
| Method | Path | Auth | Request / Response | Description |
|---|---|---|---|---|
| `GET` | `/api/gemini/status` | Public | -> `{configured, key_count, masked_key, default_model, available_models}` | Reports masked key pool status and configured default model (`get_gemini_status()`). |
| `POST` | `/api/gemini/settings` | `admin`, `network_engineer` | `GeminiSettingsRequest` (`api_key`, `default_model`) | Persists comma-separated API keys (`GEMINI_API_KEY` / `GEMINI_API_KEYS`) and `GEMINI_MODEL` to `.env` (`save_gemini_settings()`). |
| `POST` | `/api/gemini/test` | Public | `GeminiTestRequest` (`api_key`, `model`) | Tests live Gemini REST API connectivity and model fallback (`test_gemini_connection()`). |
| `POST` | `/api/gemini/auto-configure` | `admin`, `network_engineer` | `GeminiAutoConfigureRequest` (`prompt`, `model`, `replace_links`, `api_key`) | Wires placed canvas devices and generates Cisco IOS & host configs (`auto_wire_and_configure_with_gemini()`), falling back to `_fallback_local_auto_wire()` on cloud errors (`400` if key missing). |
| `POST` | `/api/gemini/diagnose-and-fix` | `admin`, `network_engineer` | `GeminiDiagnoseRequest` (`prompt`, `model`, `api_key`) | Repairs broken links/configs and verifies green UP links & pings (`diagnose_and_fix_topology_with_gemini()`). |
| `POST` | `/api/gemini/chat/stream` | `admin`, `network_engineer` | `GeminiChatRequest` (`message`, `images`, `history`, `mode`, `model`, `api_key`) -> `text/event-stream` | Streams real-time SSE events while executing multimodal floorplan/topology generation (`execute_gemini_project_stream()`). |

#### SSE Events Emitted by `POST /api/gemini/chat/stream`
| Event | Payload Fields | Description |
|---|---|---|
| `phase` | `step`, `label`, `progress` | Real-time progress & 2s heartbeat messages (`analyzing`, `placing`, `configuring`, `wiring`, `verifying`). |
| `plan` | `model_used`, `assistant_reply`, `design_summary`, `addressing_plan`, `vision_notes`, `workspace_action`, `total_devices`, `total_links`, `total_zones`, `progress` | Emitted once JSON blueprint is ready for execution. |
| `clear` | `removed`, `message` | Emitted when `workspace_action == "replace_all"` clears prior canvas rows. |
| `zone` | `id`, `label`, `x`, `y`, `w`, `h`, `color` | Persisted architectural zone/room box. |
| `remove_link` / `remove_device` | Deleted link or device payload | Emitted in `modify` mode for incremental removals. |
| `device` | Provisioned/updated device node | Streamed per device created/updated on canvas. |
| `config` | Device config/GoldenConfig status | Emitted as IOS/host configurations are saved. |
| `link` | Validated `TopologyLink` status | Emitted during wiring and after `revalidate_all_links()`. |
| `verify` | `verification`, `progress` | Emitted with link UP counts and ICMP Ping test results. |
| `done` | `status`, `model_used`, `workspace_action`, `assistant_reply`, `zones_count`, `devices_count`, `links_count`, `verification`, `progress` | Final completion event (`100%`). |
| `error` | `detail`, `message` | Terminal error event if validation or key resolution fails. |

---

## 2. Multimodal Gemini Vision & CCIE Deterministic Engine

Implemented in `backend/app/services/gemini_service.py`:

### 2.1 Multi-Key Pooling (`_resolve_api_keys`)
- `_resolve_api_keys(override_key)` parses comma-, newline-, semicolon-, or whitespace-separated API keys from `override_key`, `.env` (`GEMINI_API_KEYS` / `GEMINI_API_KEY`), and `settings.GEMINI_API_KEY`, deduplicating tokens longer than 10 characters.
- `_post_gemini_generate()` iterates across `key_pool` and automatically rotates to the next key on HTTP `401`, `403`, or `429` (quota exhausted).

### 2.2 Model Fallback Chain (`_build_model_candidates` & `FALLBACK_FLASH_CHAIN`)
- `DEFAULT_GEMINI_MODEL = "gemini-flash-lite-latest"`.
- Deprecated models (`DEPRECATED_GEMINI_MODELS`: `gemini-2.0-flash`, `gemini-2.0-flash-lite`, `gemini-2.5-flash`, `gemini-2.5-pro`, `gemini-1.5-flash`, `gemini-1.5-pro`) automatically resolve to `DEFAULT_GEMINI_MODEL`.
- `_build_model_candidates(preferred_model)` orders the requested model first, followed by `FALLBACK_FLASH_CHAIN`:
  1. `gemini-3-flash-preview`
  2. `gemini-flash-lite-latest`
  3. `gemini-3.5-flash-lite`
  4. `gemini-3.5-flash`
  5. `gemini-3.6-flash`
  6. `gemini-flash-latest`
- Recoverable HTTP status codes (`404`, `429`, `500`, `503`) immediately fall back to the next candidate model; Pass 2 performs a final lite-model retry (`gemini-flash-lite-latest`, `gemini-3.5-flash-lite`) across all keys.

### 2.3 25s Attempt Timeout + 20s Streaming Fallback
- `_post_gemini_generate()` enforces a strict **25.0s** default HTTP timeout per attempt (`httpx.Client(timeout=timeout)`).
- Inside `execute_gemini_project_stream()`:
  - Gemini REST calls run in a background thread (`_worker`) with `timeout=25.0`.
  - The main generator polls `th.join(timeout=2.0)` and emits cycling `phase` heartbeats (*"Analyzing floorplan rooms and devices..."*, *"Extracting architectural zones and boundaries..."*, *"Generating network topology and subnets..."*, *"Applying room coordinates and port assignments..."*, etc.) so the UI never freezes.
  - If `wait_sec >= 20` (for `new_project`/`auto`, attached images, or floorplan keywords) or if cloud generation errors (`status == "err"`), the stream seamlessly invokes `_generate_deterministic_floorplan_blueprint(message)` with `used_model = "CCIE-Floorplan-Architect (Deterministic Engine)"`.

### 2.4 23-Room Floorplan Zone Extraction & Strict Bounds Clamping
- `_scale_and_assign_positions()` normalizes both `box_2d` (`[ymin, xmin, ymax, xmax]`), `point` (`[y, x]`), and `norm_x`/`norm_y`/`norm_w`/`norm_h` (auto-scaling `0.0..1.0` floats to `0..1000.0`).
- `_deoverlap_and_align_zones()` trims vertically overlapping sibling rooms and fits macro containers (`Branch 1`, `Branch 2`, `Data Centers`) around their matching rooms using spatial midpoint splitting (via `WE` center or `(min_x + max_x) / 2`) so `Branch 2` never bleeds into `Branch 1` and `Data Centers` stays strictly below `y=738`.
- `_match_device_to_room_zone()` maps device hostnames using word-boundary token matching across all **23 floorplan zones**:
  - **Branch 1 (12 Department Rooms)**: `HR & accounting`, `IT & department`, `ENG & design`, `operation`, `management`, `security`, `planning & projects`, `inventory`, `PR & customer service`, `meetings & training`, `safety & quality`, `maintenance & support`.
  - **Branch 2 (4 Floors)**: `floor 1`, `floor 2`, `floor 3`, `floor 4`.
  - **Central Backbone**: `WE`.
  - **Data Centers (6 Cloud Zones)**: `youtube`, `linkedin`, `instagram`, `facebook`, `whatsapp`, `google`.
- `_snap_devices_into_zones()`, `_compute_perimeter_slots()`, `_expand_host_clusters()`, and the collision repulsion loop in `_scale_and_assign_positions()` clamp every device strictly inside its owning room's inner safe area:
  - Horizontal: `[room.x + 34, room.x + room.w - 34]`
  - Vertical: `[room.y + 48, room.y + room.h - 28]` (preserving 48px top title clearance)
  - Symmetrical Data Center server/router placement and clean triangle layout (`Switch` top-center `y+62`, `PC-1` bottom-left, `PC-2` bottom-right) for 2-PC Branch 1 rooms.
- `_prune_empty_inner_zones()` preserves macro containers (`Branch 1`, `Branch 2`, `Data Centers`, `WE`) and prunes any orphan inner room with 0 devices.

### 2.5 Deterministic CCIE Blueprint Engine (`_generate_deterministic_floorplan_blueprint`)
- Produces a complete, non-overlapping campus architecture shifted `+18px` down (`y=58`) to clear the top-left toolbar:
  - **Branch 1** (`x=30, y=58, w=720, h=680`): 3×4 grid of 12 department rooms (`w=220, h=148`), each populated with an Access Switch (`SW-HR`..`SW-MNT`) + 2 PCs (`*-PC-1`, `*-PC-2`), wired to `R-B1` (`Gi0/1`..`Gi0/12`) on subnets `192.168.10.0/24`..`192.168.130.0/24`.
  - **WE Backbone Lane** (`x=770, y=58, w=170, h=680`): Houses `R-B1`, `R-CORE`, `R-B2`, and `R-DC` interconnected via `/30` WAN links (`10.0.1.0/30`, `10.0.2.0/30`, `10.0.3.0/30`).
  - **Branch 2** (`x=960, y=58, w=720, h=680`): 4 stacked floors (`floor 1`..`floor 4`, `w=690, h=150`), each with a floor switch (`SW-F1`..`SW-F4`) + 4 perimeter PCs (`192.168.101.0/24`..`192.168.104.0/24`).
  - **Data Centers** (`x=30, y=768, w=1650, h=250`): 6 side-by-side Data Center boxes (`w=255, h=195`) for `youtube`, `linkedin`, `instagram`, `facebook`, `whatsapp`, and `google`, each with an `Enterprise Server` (`172.16.1.10`..`172.16.6.10`) wired to `R-DC`.
  - All routers run `router ospf 1` (`network 0.0.0.0 255.255.255.255 area 0`) and SSH v2 hardening for full end-to-end ICMP reachability.

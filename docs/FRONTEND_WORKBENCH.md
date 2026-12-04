# NetForge Studio — Frontend Workbench & Canvas Engine

This document covers the browser-based NetForge Studio workbench UI, the interactive SVG topology canvas engine, and the multimodal AI Project Studio copilot.

All frontend assets live under [`backend/app/static/`](../backend/app/static/):

| File | Responsibility |
| :--- | :--- |
| [`index.html`](../backend/app/static/index.html) | Responsive dark-theme shell, top navigation & export bar, sidebar tabs, and modals |
| [`js/core.js`](../backend/app/static/js/core.js) | Auth initialization, tab routing, device inventory, config templates, drift, compliance, predictive health, and audit trail |
| [`js/canvas.js`](../backend/app/static/js/canvas.js) | Interactive Packet Tracer-style SVG topology workspace, CAD theming, cable routing, architectural layout, collision avoidance, PDU ping animation, and device CLI inspector |
| [`js/copilot.js`](../backend/app/static/js/copilot.js) | Multimodal AI Project Studio (image upload/paste/drag-drop, SSE live preview streaming, and 15s inactivity watchdog fallback) |
| [`js/gemini.js`](../backend/app/static/js/gemini.js) | Gemini Network Architect modal, API key/model configuration, auto-configure, and diagnose-and-fix flows |

---

## 1. Workbench UI & Tabs

Navigation is managed by `switchTab(tabId)` in [`core.js`](../backend/app/static/js/core.js), which toggles `.tab-content` sections (`#${tabId}-tab`) and refreshes the active view's data:

### Top Header & Export Bar ([`index.html`](../backend/app/static/index.html))
- **Gemini API Key Status (`#nav-gemini-status-btn`)**: Displays live API key/model readiness and opens the Gemini Network Architect modal via `openGeminiArchitectModal(true)`.
- **Segmented Export Group (Desktop & Mobile)**:
  - **`.pkt`** (`href="/api/export/pkt" download="netforge_topology.pkt"`): One-click native Cisco Packet Tracer binary download.
  - **`.gns3`** (`href="/api/export/gns3" download="topology.gns3"`): GNS3 project file download.
  - **`PT Kit`** (`href="/api/export/packet-tracer" download="cisco_packet_tracer_kit.zip"`): Full Packet Tracer ZIP kit with IOS configs and topology guide.
- **Add Device (`openAddDeviceModal()`)**: Opens the custom device creation modal (`submitNewDevice()`).

### Sidebar Navigation & Workbench Tabs
1. **Topology Studio (`overview-tab`)**:
   - Unified inline engineering metrics strip + interactive SVG canvas (`#topology-svg`) with zoom (`zoomCanvasBy()`, `resetCanvasZoom()`), Light/Dark CAD theme toggle (`toggleCanvasTheme()`), auto-arrange (`autoArrangeCanvas()`), and bottom equipment/cable dock (`selectDockCategory()`).
   - **Device Inventory** (`loadDevices()`, `deleteDevice()`, `clearAllDevices()`, `loadSampleLab()`): Live device table, topology counts in the sidebar rail (`#sidebar-total-nodes`, `#sidebar-routers-count`, `#sidebar-switches-count`, `#sidebar-pcs-count`, `#sidebar-links-count`), and telemetry chart (`updateChart()`).
2. **AI Project Studio (`copilot-tab`)**:
   - Entered via `onEnterCopilotTab()`. Splits into the multimodal chat thread (`#copilot-messages`) and live synchronized SVG preview stage (`renderCopilotLiveStage()`).
3. **Config & Deploy (`config-tab`)**:
   - Category & preset template builder (`renderConfigCategories()`, `renderTemplatePresets()`, `onTemplatePresetChanged()`), golden config generation (`generateConfig()`, `copyGeneratedConfig()`), and SSH/simulated deployment (`deployConfig()`).
4. **Drift & Baselines (`drift-tab`)**:
   - Configuration drift scanner (`runDriftScan()`, `loadDrift()`) with side-by-side baseline diff modal (`openDiffModal()`, `closeDiffModal()`).
5. **Compliance Rules (`compliance-tab`)**:
   - Automated security and IOS compliance auditing (`runComplianceScan()`, `loadCompliance()`).
6. **Predictive Health (`predictive-tab`)**:
   - Telemetry anomaly & risk prediction dashboard (`loadPredictive()`, `triggerDemoIncident()`).
7. **Audit Trail (`audit-tab`)**:
   - Chronological action and deployment log (`loadAudit()`).

### Gemini Network Architect Modal ([`gemini.js`](../backend/app/static/js/gemini.js))
- Opened via `openGeminiArchitectModal()` / `openGeminiTroubleshooter()` and closed with `closeGeminiArchitectModal()`.
- Supports API key management (`loadGeminiStatus()`, `saveGeminiKeySettings()`, `testGeminiApi()`), preset prompts (`setGeminiPreset()`), full-topology auto-configuration (`runGeminiAutoConfigure()`), and automated issue diagnosis/remediation (`runGeminiDiagnoseAndFix()`).

---

## 2. Interactive Canvas Engine (`canvas.js`)

[`canvas.js`](../backend/app/static/js/canvas.js) powers both the main Topology Studio canvas (`renderCanvas()`) and reusable live previews (`renderTopologyPreviewSvg()`).

### SVG Rendering & Light/Dark CAD Themes
- **Auto ViewBox (`computeSvgContentBounds()`, `applySvgAutoViewBox()`)**: Dynamically frames all nodes and zone boxes with zoom scaling (`ptZoomScale`).
- **CAD Theme Toggle (`toggleCanvasTheme()`)**: Switches between the dark engineering canvas and a light CAD blueprint theme (`isPtLightTheme`), updating zone fills, link stroke colors, port labels, and node icon plates (`buildNodeIconSvg()`).
- **Interactive Tools (`setPtTool()`)**: Supports `select` (drag-and-drop with `stopDrag()` persistence), `ping` (Simple PDU), `delete`, device stamping (`activateDeviceStamp()`, `placeNewDeviceAt()`), and cable placement (`activateCablePlacement()`, `showPortPickerPopover()`, `createTopologyLinkRequest()`).

### Perimeter Port Anchors & Zero-Overlap Cable Routing
- **`getLinkParallelOffset(link, allLinks)`**: Detects multiple sibling links between the same pair of devices and assigns symmetric perpendicular offsets (`±7px`, `±14px`, etc.) so parallel/redundant cables run cleanly side-by-side.
- **`getNodePortAnchor(node, angle, fanIndex, perpOffset, distScale)`**: Computes device-type-specific perimeter exit/entry coordinates (`router`, `server`, `switch`, `l3_switch`, `pc`, `laptop`) plus angular port fan-out stagger (`((fanIndex % 5) - 2) * 5`) so cables never converge into a single center point.
- **`computeLinkGeometry(src, tgt, perpOffset, fanIndex)`**: Combines perimeter anchors, perpendicular offsets, link status indicator triangles (`ptTrianglePoints()`), and outward-pushed port labels (`Gi0/0`, `Fa0/1`, `Se0/0/0`) that avoid node hostname/IP stacks. `updateConnectedLinks()` recalculates geometry in real time while dragging nodes.

### 26-Zone Architectural Layout & Room-Bounded Collision Avoidance
- **`classifyDeviceZone(node)`**: Maps device hostnames and roles into:
  - **Branch 1 (12 Department Rooms)**: `HR & accounting` (`HR`), `operation` (`OPS`), `IT & department` (`IT`), `planning & projects` (`PLN`), `management` (`MGT`/`MGMT`), `ENG & design` (`ENG`), `meetings & training` (`MTG`), `PR & customer service` (`PR`), `inventory` (`INV`), `security` (`SEC`), `safety & quality` (`SAF`), and `maintenance & support` (`MNT`).
  - **WE / Backbone Lane**: `WE`, `ISP`, `BACKBONE`, `WAN`.
  - **Branch 2 (4 Floors)**: `Floor 1`..`Floor 4` (`F1`..`F4`) plus Branch 2 Core (`B2`).
  - **Data Centers**: `youtube`, `linkedin`, `instagram`, `facebook`, `whatsapp`, `google`, and `WE` DC.
- **`arrangeFloorplanArchitecture()` & `executeArchitecturalArrangement()`**:
  - Uses unified non-overlapping macro containers (`y >= 60` to clear the top-left floating toolbar pills):
    - **Branch 1**: `x=30, y=60, w=720, h=680` (3×4 grid of 12 rooms, each `220×148`).
    - **Backbone (WE/ISP)**: `x=770, y=60, w=170, h=680`.
    - **Branch 2**: `x=960, y=60, w=720, h=680` (4 stacked horizontal floors `Floor 1`..`Floor 4`, each `690×150`, with `SW-F3` offset inward at `cell.x + 105` for vertical trunk corridor clearance).
    - **Data Centers**: `x=30, y=768, w=1650, h=250` (6 side-by-side DC boxes `255×195` with symmetrical server/router facing).
  - Falls back to `arrangeHierarchicalLayout()` for non-floorplan topologies.
- **Empty Inner Room Hiding (`renderTopologyZonesSvg()`)**: Macro frames (`Branch 1`, `Branch 2`, `Data Centers`) and the backbone lane remain visible, while inner rooms containing `0` nodes are hidden so orphan boxes are never drawn. The top-left `Branch 1` macro label is right-aligned (`text-anchor="end"`) to stay clear of the floating toolbar.
- **Load-Time Room Clamping & `resolveNodeCollisions()`**:
  - `findNodeOwningZone(node, zones)` resolves each node's owning inner room.
  - `clampNodeToZone(node, zone)` and `clampAllNodesToZones(nodes, zones)` clamp nodes strictly inside `[zone.x + 32, zone.x + zone.w - 32]` and `[zone.y + 46, zone.y + zone.h - 26]` (strictly below the top room title bar).
  - Called in `loadCanvasTopology()` (persisting corrected DB positions), `renderCanvas()`, and after every repulsion iteration in `resolveNodeCollisions()` so repulsion never pushes nodes out of their rooms or onto room titles.
  - `findCollisionFreeSlot()` prevents newly stamped or dropped devices from overlapping existing nodes.

### Simple PDU Ping Animation & Tabbed Device Inspector CLI
- **Simple PDU Ping (`executePingFromCanvas()`, `submitPingSimulation()`, `openPingModal()`)**: Sends ICMP simulation requests between source/target devices, logs results to `#pdu-scenario-tbody` (`appendPduScenarioRow()`, `clearPduHistory()`), and animates a moving packet dot hop-by-hop across SVG links via `animatePacketPath()`.
- **Tabbed Device Inspector (`openPtDeviceModal(deviceId, initialTab)`, `switchPtModalTab()`)**:
  - **Config Tab**: Edit hostname, IP, subnet mask, gateway (`savePtDeviceBasicConfig()`), or full IOS running config (`savePtFullConfig()`, `copyPtFullConfig()`), or delete the device (`deleteCurrentModalDevice()`).
  - **CLI Tab**: Interactive Cisco IOS terminal (`submitCliCommand()`, `runQuickCliCmd()`) executing simulated/live commands (`show ip interface brief`, `show running-config`, `ping`, etc.) with output logged to `logSimulationConsole()`.

---

## 3. Multimodal AI Copilot (`copilot.js`)

[`copilot.js`](../backend/app/static/js/copilot.js) drives the **AI Project Studio** tab (`sendCopilotProjectMessage()`):

### Image Upload, Paste & Drag-and-Drop
- Supports file selection (`handleCopilotFilesSelected()`), clipboard paste (`onCopilotPaste()`), and drag-and-drop (`onCopilotDrop()`).
- `readFileAsNormalizedPng()` normalizes attached topology diagrams in-browser onto an HTML5 `<canvas>` (capped at 1600px max dimension) before encoding to PNG data URLs.
- Maintains pinned diagram context (`copilotReferenceImages`, `copilotReuseRefImages`, `clearCopilotReferenceImages()`) across follow-up turns unless `mode === "new_project"`.

### SSE Live Execution Stream
- Streams `POST /api/gemini/chat/stream` and processes real-time Server-Sent Events (`phase`, `plan`, `clear`, `zone`, `remove_device`, `remove_link`, `device`, `config`, `link`, `verify`, `done`, `error`).
- Updates execution cards (`createAssistantExecutionCard()`, `upsertStepRow()`), stage progress (`setCopilotStageStatus()`), execution console (`appendCopilotExecLog()`), and the live preview SVG (`renderCopilotLiveStage()`, `findPreviewHopPath()`).
- Upon completion, synchronizes the main Topology Studio, Device Inventory, and Audit Trail (`loadCanvasTopology()`, `loadDevices()`, `loadAudit()`).

### 15-Second Stream Inactivity Watchdog Fallback
- **`STREAM_INACTIVITY_LIMIT_MS = 15000`**: Every `reader.read()` call is wrapped in `readChunkWithWatchdog(reader, STREAM_INACTIVITY_LIMIT_MS)`.
- If the SSE stream stalls for more than 15 seconds without emitting an event, `readChunkWithWatchdog()` throws `STREAM_INACTIVITY_TIMEOUT`, which triggers `handleStreamInactivityFallback(card, message)`:
  1. Cancels the stalled stream reader cleanly.
  2. Marks the execution card complete with an emerald status indicator and bilingual (English/Arabic) synchronization confirmation.
  3. Pulls the latest nodes, links, and zones from the backend database (`loadCanvasTopology()`, `loadDevices()`, `loadAudit()`) and re-renders `renderCopilotLiveStage()`.
  4. Re-enables the Send button (`isCopilotStreaming = false`) so the workbench never freezes on `"Initializing..."` or `"Synthesizing..."`.

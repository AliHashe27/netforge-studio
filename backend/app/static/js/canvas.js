/* ============================================================================
 * NetForge Studio — Packet Tracer Logical Workspace, Cable Engine & CLI Dialog
 * ============================================================================ */

let canvasNodes = [];
let canvasLinks = [];
let canvasZones = [];
let ptZoomScale = 1.0;
let isDraggingNode = false;
let draggedNodeObj = null;
let dragStartMouse = { x: 0, y: 0 };
let dragMovedDistance = 0;
let dragStartPos = { offsetX: 0, offsetY: 0 };
let currentSelectedLink = null;

let activePtTool = "select"; // 'select' | 'pdu' | 'delete' | 'place_device' | 'cable'
let pendingPlaceSpec = null;
let activeCableType = "auto";
let pendingCableSource = null;
let pendingPduSource = null;
let isPtLightTheme = true;
let activeDockCategory = "routers";
let currentModalDevice = null;

const PT_DOCK_CATALOG = {
  routers: [
    { label: "Cisco 2911", device_type: "router", role: "Cisco 2911 Router", prefix: "R", iconSvg: "router", desc: "Gi0/0-2, Se0/0/0-1" },
    { label: "ISR 4331 Edge", device_type: "router", role: "Edge/WAN Router", prefix: "R", iconSvg: "router", desc: "WAN / OSPF / BGP" }
  ],
  switches: [
    { label: "Catalyst 2960 (L2)", device_type: "switch", role: "Access Switch", prefix: "SW", iconSvg: "switch", desc: "24x Fa0 + 2x Gi0" },
    { label: "Catalyst 3560 (L3)", device_type: "l3_switch", role: "Multilayer L3 Switch", prefix: "L3SW", iconSvg: "l3_switch", desc: "SVI & Inter-VLAN" }
  ],
  end_devices: [
    { label: "Workstation PC", device_type: "pc", role: "End Device PC", prefix: "PC", iconSvg: "pc", desc: "FastEthernet0" },
    { label: "Laptop Host", device_type: "laptop", role: "End Device Laptop", prefix: "LAP", iconSvg: "laptop", desc: "Client DHCP/Static" },
    { label: "Enterprise Server", device_type: "server", role: "Enterprise Server", prefix: "SRV", iconSvg: "server", desc: "DNS / DHCP / Web" }
  ],
  cables: [
    { label: "Auto-Select", cable_type: "auto", color: "#d97706", dash: "none", desc: "Matches port & role" },
    { label: "Straight-Through", cable_type: "straight_through", color: "#16a34a", dash: "none", desc: "PC-SW / SW-Router" },
    { label: "Crossover", cable_type: "crossover", color: "#2563eb", dash: "6,4", desc: "SW-SW / Router-Router" },
    { label: "Serial DTE/DCE", cable_type: "serial", color: "#dc2626", dash: "4,3", desc: "Serial0/0/x WAN" },
    { label: "Fiber Optic", cable_type: "fiber", color: "#ea580c", dash: "none", desc: "High-speed uplink" }
  ]
};

function dockMiniIcon(kind) {
  if (kind === "router") {
    return `<svg class="w-7 h-7 shrink-0" viewBox="-26 -22 52 44"><ellipse cx="0" cy="4" rx="21" ry="11" fill="#0369a1" stroke="#0c4a6e" stroke-width="1.4"/><ellipse cx="0" cy="-4" rx="21" ry="11" fill="#0ea5e9" stroke="#bae6fd" stroke-width="1.2"/><path d="M-9 -6 L-3 -6 M-9 -6 L-6 -9 M-9 -6 L-6 -3 M9 -2 L3 -2 M9 -2 L6 1 M9 -2 L6 -5" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/></svg>`;
  }
  if (kind === "l3_switch") {
    return `<svg class="w-7 h-7 shrink-0" viewBox="-24 -22 48 44"><rect x="-17" y="-14" width="34" height="28" rx="3" fill="#0284c7" stroke="#075985" stroke-width="1.5"/><circle cx="0" cy="0" r="8" fill="none" stroke="#fff" stroke-width="1.4"/><path d="M-11 0 L11 0 M0 -11 L0 11 M-7 -7 L7 7 M-7 7 L7 -7" stroke="#e0f2fe" stroke-width="1.4"/></svg>`;
  }
  if (kind === "pc") {
    return `<svg class="w-7 h-7 shrink-0" viewBox="-24 -22 48 44"><rect x="-18" y="-15" width="27" height="19" rx="2" fill="#334155" stroke="#0284c7" stroke-width="1.6"/><rect x="-15" y="-12" width="21" height="13" fill="#38bdf8" opacity="0.85"/><path d="M-8 5 L0 5 M-12 9 L4 9" stroke="#94a3b8" stroke-width="1.8"/><rect x="12" y="-12" width="8" height="23" rx="1" fill="#475569" stroke="#cbd5e1" stroke-width="1"/></svg>`;
  }
  if (kind === "laptop") {
    return `<svg class="w-7 h-7 shrink-0" viewBox="-24 -20 48 40"><rect x="-15" y="-14" width="30" height="17" rx="1.5" fill="#1e293b" stroke="#60a5fa" stroke-width="1.5"/><polygon points="-18,4 18,4 22,12 -22,12" fill="#64748b" stroke="#cbd5e1" stroke-width="1"/></svg>`;
  }
  if (kind === "server") {
    return `<svg class="w-7 h-7 shrink-0" viewBox="-20 -22 40 44"><rect x="-11" y="-17" width="22" height="34" rx="2" fill="#1e293b" stroke="#10b981" stroke-width="1.5"/><line x1="-7" y1="-9" x2="7" y2="-9" stroke="#34d399" stroke-width="1.8"/><line x1="-7" y1="-2" x2="7" y2="-2" stroke="#34d399" stroke-width="1.8"/><circle cx="5" cy="9" r="1.8" fill="#22c55e"/></svg>`;
  }
  return `<svg class="w-7 h-7 shrink-0" viewBox="-26 -20 52 40"><polygon points="-20,-6 -12,-14 22,-14 14,-6" fill="#38bdf8" stroke="#0369a1" stroke-width="1.2"/><rect x="-20" y="-6" width="34" height="17" fill="#0284c7" stroke="#0c4a6e" stroke-width="1.2"/><path d="M-12 0 L6 0 M2 -3 L6 0 L2 3 M6 6 L-12 6 M-8 3 L-12 6 L-8 9" stroke="#fff" stroke-width="1.5" stroke-linecap="round"/></svg>`;
}

function selectDockCategory(cat) {
  activeDockCategory = cat;
  document.querySelectorAll(".dock-cat-btn").forEach((btn) => {
    btn.className = "dock-cat-btn px-2 py-1.5 rounded bg-[#0d1118] border border-[#232b3a] text-slate-400 hover:text-white text-[11px] font-medium flex items-center gap-1.5 transition-colors";
  });
  const activeBtn = document.getElementById(`dock-cat-${cat}`);
  if (activeBtn) {
    activeBtn.className = "dock-cat-btn px-2 py-1.5 rounded bg-[#162336] border border-[#0284c7] text-sky-200 text-[11px] font-semibold flex items-center gap-1.5 transition-colors";
  }

  const container = document.getElementById("pt-dock-items");
  if (!container) return;
  container.innerHTML = "";

  const items = PT_DOCK_CATALOG[cat] || [];
  items.forEach((item) => {
    const card = document.createElement("button");
    card.type = "button";
    if (cat === "cables") {
      card.className = "text-left px-3 py-1.5 rounded bg-[#121722] hover:bg-[#192130] border border-[#232b3a] hover:border-[#374660] flex items-center gap-2.5 transition-colors";
      card.innerHTML = `
        <svg class="w-7 h-4 shrink-0" viewBox="0 0 28 16"><line x1="2" y1="8" x2="26" y2="8" stroke="${item.color}" stroke-width="2.5" stroke-dasharray="${item.dash}"/></svg>
        <div>
          <div class="text-[11px] font-semibold text-slate-100 leading-tight">${escapeHtml(item.label)}</div>
          <div class="text-[10px] text-slate-400 font-mono">${escapeHtml(item.desc)}</div>
        </div>
      `;
      card.onclick = () => activateCablePlacement(item);
    } else {
      card.className = "text-left cursor-grab active:cursor-grabbing px-3 py-1.5 rounded bg-[#121722] hover:bg-[#192130] border border-[#232b3a] hover:border-[#0284c7] flex items-center gap-2.5 transition-colors";
      card.setAttribute("draggable", "true");
      card.ondragstart = (ev) => {
        ev.dataTransfer.setData("application/json", JSON.stringify(item));
      };
      card.onclick = () => activateDeviceStamp(item);
      card.innerHTML = `
        ${dockMiniIcon(item.iconSvg)}
        <div>
          <div class="text-[11px] font-semibold text-slate-100 leading-tight">${escapeHtml(item.label)}</div>
          <div class="text-[10px] text-slate-400 font-mono">${escapeHtml(item.desc)}</div>
        </div>
      `;
    }
    container.appendChild(card);
  });
}

function setPtTool(tool) {
  activePtTool = tool;
  pendingPlaceSpec = null;
  pendingCableSource = null;
  pendingPduSource = null;
  hidePortPopover();
  hidePreviewCable();

  document.querySelectorAll(".pt-tool-btn").forEach((b) => {
    b.className = "pt-tool-btn px-2.5 py-1 rounded bg-[#151b26] hover:bg-[#1d2534] text-slate-300 font-medium border border-[#252e3f] flex items-center gap-1.5 transition-colors";
  });

  const activeBtn = document.getElementById(`pt-tool-${tool}`);
  if (activeBtn) {
    const activeStyles = tool === "delete"
      ? "bg-red-900/70 text-red-100 border-red-600"
      : tool === "pdu"
        ? "bg-emerald-900/70 text-emerald-100 border-emerald-600"
        : "bg-[#0284c7] text-white border-[#0ea5e9]";
    activeBtn.className = `pt-tool-btn px-2.5 py-1 rounded ${activeStyles} font-semibold border flex items-center gap-1.5 transition-colors`;
  }

  const hint = document.getElementById("pt-active-mode-hint");
  const canvas = document.getElementById("canvas-container");
  if (!hint || !canvas) return;
  if (tool === "select") {
    hint.innerText = "Select tool — drag nodes or click to open Config/CLI";
    canvas.style.cursor = "default";
  } else if (tool === "pdu") {
    hint.innerText = "Simple PDU — click source node, then target node";
    canvas.style.cursor = "crosshair";
  } else if (tool === "delete") {
    hint.innerText = "Delete tool — click any node or cable to remove";
    canvas.style.cursor = "not-allowed";
  }
}

function activateDeviceStamp(item) {
  activePtTool = "place_device";
  pendingPlaceSpec = item;
  pendingCableSource = null;
  pendingPduSource = null;
  hidePortPopover();
  hidePreviewCable();
  document.getElementById("pt-active-mode-hint").innerText = `Place ${item.label} — click anywhere on canvas`;
  document.getElementById("canvas-container").style.cursor = "crosshair";
}

function activateCablePlacement(cableItem) {
  activePtTool = "cable";
  activeCableType = cableItem.cable_type;
  pendingPlaceSpec = null;
  pendingCableSource = null;
  pendingPduSource = null;
  hidePortPopover();
  hidePreviewCable();
  document.getElementById("pt-active-mode-hint").innerText = `Cable (${cableItem.label}) — click source node to choose port`;
  document.getElementById("canvas-container").style.cursor = "crosshair";
}

function onCanvasDragOver(e) {
  e.preventDefault();
}

async function onCanvasDrop(e) {
  e.preventDefault();
  const raw = e.dataTransfer.getData("application/json");
  if (!raw) return;
  try {
    const item = JSON.parse(raw);
    const coords = getCanvasCoordsFromEvent(e);
    await placeNewDeviceAt(item, coords.x, coords.y);
  } catch (err) {
    console.error("Drop error:", err);
  }
}

async function onCanvasClick(e) {
  hidePortPopover();
  if (activePtTool === "place_device" && pendingPlaceSpec) {
    const coords = getCanvasCoordsFromEvent(e);
    await placeNewDeviceAt(pendingPlaceSpec, coords.x, coords.y);
  }
}

function getCanvasCoordsFromEvent(e) {
  const svg = document.getElementById("topology-svg");
  if (!svg) return { x: 150, y: 150 };
  const ctm = svg.getScreenCTM && svg.getScreenCTM();
  if (ctm && svg.createSVGPoint) {
    const pt = svg.createSVGPoint();
    pt.x = e.clientX;
    pt.y = e.clientY;
    const mapped = pt.matrixTransform(ctm.inverse());
    return { x: mapped.x, y: mapped.y };
  }
  const rect = svg.getBoundingClientRect();
  return {
    x: Math.max(35, e.clientX - rect.left),
    y: Math.max(35, e.clientY - rect.top)
  };
}

function zoomCanvasBy(factor) {
  ptZoomScale = Math.max(0.45, Math.min(3.5, ptZoomScale * factor));
  applySvgAutoViewBox(document.getElementById("topology-svg"), canvasNodes, canvasZones, ptZoomScale);
}

function resetCanvasZoom() {
  ptZoomScale = 1.0;
  applySvgAutoViewBox(document.getElementById("topology-svg"), canvasNodes, canvasZones, ptZoomScale);
}

function computeSvgContentBounds(nodesList, zonesList) {
  let minX = 0;
  let minY = 0;
  let maxX = 920;
  let maxY = 465;

  const hasContent = (nodesList && nodesList.length > 0) || (zonesList && zonesList.length > 0);
  if (!hasContent) return { x: 0, y: 0, w: 920, h: 465 };

  let bx0 = Infinity, by0 = Infinity, bx1 = -Infinity, by1 = -Infinity;
  (nodesList || []).forEach((n) => {
    const nx = Number(n.x || 0);
    const ny = Number(n.y || 0);
    bx0 = Math.min(bx0, nx - 65);
    by0 = Math.min(by0, ny - 55);
    bx1 = Math.max(bx1, nx + 65);
    by1 = Math.max(by1, ny + 65);
  });
  (zonesList || []).forEach((z) => {
    const zx = Number(z.x || 0);
    const zy = Number(z.y || 0);
    const zw = Number(z.w || 180);
    const zh = Number(z.h || 140);
    bx0 = Math.min(bx0, zx - 25);
    by0 = Math.min(by0, zy - 36);
    bx1 = Math.max(bx1, zx + zw + 25);
    by1 = Math.max(by1, zy + zh + 25);
  });

  if (Number.isFinite(bx0)) {
    const fitsCompact = bx0 >= 0 && by0 >= 0 && bx1 <= 920 && by1 <= 465;
    if (fitsCompact) {
      return { x: 0, y: 0, w: 920, h: 465 };
    }
    minX = Math.max(0, Math.floor(bx0));
    minY = Math.max(0, Math.floor(by0));
    maxX = Math.ceil(bx1);
    maxY = Math.ceil(by1);
  }
  return { x: minX, y: minY, w: Math.max(920, maxX - minX), h: Math.max(465, maxY - minY) };
}

function applySvgAutoViewBox(svgEl, nodesList, zonesList, zoomScale = 1.0) {
  if (!svgEl) return { x: 0, y: 0, w: 920, h: 465 };
  const base = computeSvgContentBounds(nodesList, zonesList);
  const cx = base.x + base.w / 2;
  const cy = base.y + base.h / 2;
  const zw = base.w / Math.max(0.25, zoomScale);
  const zh = base.h / Math.max(0.25, zoomScale);
  const vx = Math.round((cx - zw / 2) * 10) / 10;
  const vy = Math.round((cy - zh / 2) * 10) / 10;
  svgEl.setAttribute("viewBox", `${vx} ${vy} ${Math.round(zw * 10) / 10} ${Math.round(zh * 10) / 10}`);
  return { x: vx, y: vy, w: zw, h: zh };
}

function renderTopologyZonesSvg(zonesGroupId, zonesList, isLight, viewW = 920, nodesList = null) {
  const zonesGroup = zonesGroupId ? document.getElementById(zonesGroupId) : null;
  if (!zonesGroup) return;
  zonesGroup.innerHTML = "";
  if (!zonesList || zonesList.length === 0) return;

  const activeNodes = Array.isArray(nodesList) ? nodesList : (typeof canvasNodes !== "undefined" ? canvasNodes : []);
  const fontScale = viewW > 1100 ? Math.min(1.85, viewW / 960) : 1.0;

  // Draw largest macro frames first (e.g. Branch 1/2) behind smaller inner room/DC frames
  const ordered = [...zonesList].sort((a, b) => (Number(b.w || 0) * Number(b.h || 0)) - (Number(a.w || 0) * Number(a.h || 0)));
  ordered.forEach((z) => {
    const color = z.color || "#38bdf8";
    const zx = Number(z.x || 0);
    const zy = Number(z.y || 0);
    const zw = Number(z.w || 0);
    const zh = Number(z.h || 0);
    const area = zw * zh;
    const lbl = (z.label || "").trim();
    const isMacro = area > 350000 || /^(branch\s*[12]|building|campus|data\s*centers)/i.test(lbl);
    const isBackboneLane = /^(backbone|\bwe\b)/i.test(lbl);

    // Hide empty inner rooms so orphan boxes are never drawn
    if (!isMacro && !isBackboneLane && activeNodes.length > 0) {
      const hasNodeInside = activeNodes.some((n) => n.x >= zx && n.x <= zx + zw && n.y >= zy && n.y <= zy + zh);
      if (!hasNodeInside) return;
    }

    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
    g.style.pointerEvents = "none";
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", zx);
    rect.setAttribute("y", zy);
    rect.setAttribute("width", Math.max(40, zw));
    rect.setAttribute("height", Math.max(40, zh));
    rect.setAttribute("rx", isMacro ? "10" : "6");
    rect.setAttribute("fill", color);
    rect.setAttribute("fill-opacity", isMacro ? (isLight ? "0.04" : "0.05") : (isLight ? "0.14" : "0.20"));
    rect.setAttribute("stroke", color);
    rect.setAttribute("stroke-opacity", isMacro ? "0.55" : "0.78");
    rect.setAttribute("stroke-width", isMacro ? "2.0" : "1.5");
    if (isMacro) rect.setAttribute("stroke-dasharray", "8,5");

    const fSize = Math.round((isMacro ? 13 : 10) * fontScale);
    const txt = document.createElementNS("http://www.w3.org/2000/svg", "text");
    // Clear top-left floating toolbar pills: align Branch 1 macro label to top-right or clear y>=58
    const isTopLeftMacro = isMacro && zx < 200 && zy < 90;
    if (isTopLeftMacro) {
      txt.setAttribute("x", zx + zw - Math.round(12 * fontScale));
      txt.setAttribute("text-anchor", "end");
      txt.setAttribute("y", zy + fSize + 6);
    } else {
      txt.setAttribute("x", zx + Math.round(9 * fontScale));
      txt.setAttribute("y", isMacro ? (zy - 6) : (zy + fSize + 4));
    }
    txt.setAttribute("fill", isLight ? "#0f172a" : "#f1f5f9");
    txt.setAttribute("font-size", `${fSize}px`);
    txt.setAttribute("font-weight", "700");
    txt.setAttribute("font-family", "IBM Plex Sans, sans-serif");
    txt.textContent = z.label || "";

    g.appendChild(rect);
    g.appendChild(txt);
    zonesGroup.appendChild(g);
  });
}

function nextDeviceNameAndIp(spec) {
  const existingNames = new Set(canvasNodes.map((n) => n.name.toUpperCase()));
  let idx = 1;
  while (existingNames.has(`${spec.prefix}${idx}`)) idx++;
  const name = `${spec.prefix}${idx}`;
  let ip = `192.168.10.${10 + canvasNodes.length}`;
  if (spec.device_type === "router") ip = `192.168.${idx}0.1`;
  else if (spec.device_type === "switch" || spec.device_type === "l3_switch") ip = `192.168.100.${20 + idx}`;
  else if (spec.device_type === "server") ip = `192.168.10.${200 + idx}`;
  else ip = `192.168.10.${100 + idx}`;
  return { name, ip };
}

function findCollisionFreeSlot(x, y, existingNodes, minDistance = 78) {
  let candX = Math.max(50, Math.round(x));
  let candY = Math.max(50, Math.round(y));
  let step = 0;
  while ((existingNodes || []).some(n => Math.hypot(n.x - candX, n.y - candY) < minDistance) && step < 20) {
    const angle = step * 0.85;
    const radius = minDistance * (1 + Math.floor(step / 6) * 0.45);
    candX = Math.max(50, Math.round(x + Math.cos(angle) * radius));
    candY = Math.max(50, Math.round(y + Math.sin(angle) * radius));
    step++;
  }
  return { x: candX, y: candY };
}

async function placeNewDeviceAt(spec, x, y) {
  const gen = nextDeviceNameAndIp(spec);
  const freeSlot = findCollisionFreeSlot(x, y, canvasNodes);
  try {
    const res = await fetch("/api/devices/custom", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${authToken}`
      },
      body: JSON.stringify({
        name: gen.name,
        ip: gen.ip,
        device_type: spec.device_type,
        role: spec.role,
        canvas_x: Math.round(freeSlot.x),
        canvas_y: Math.round(freeSlot.y),
        options: { model: spec.label, subnet_mask: "255.255.255.0" }
      })
    });
    if (!res.ok) {
      const err = await res.json();
      notify(`Failed placing ${spec.label}: ${err.detail}`, "error");
      return;
    }
    logSimulationConsole(`Placed ${spec.label}: ${gen.name} (${gen.ip}) at (${freeSlot.x}, ${freeSlot.y})`);
    await loadCanvasTopology();
    await loadDevices();
    setPtTool("select");
  } catch (err) {
    console.error("Error placing device:", err);
  }
}

function toggleCanvasTheme() {
  isPtLightTheme = !isPtLightTheme;
  const container = document.getElementById("canvas-container");
  const bgRect = document.getElementById("svg-bg-rect");
  const btn = document.getElementById("pt-theme-btn");
  if (isPtLightTheme) {
    container.classList.remove("pt-theme-dark");
    container.classList.add("pt-theme-light");
    bgRect.setAttribute("fill", "url(#ptGridMajorLight)");
    if (btn) btn.innerText = "Canvas: Light";
  } else {
    container.classList.remove("pt-theme-light");
    container.classList.add("pt-theme-dark");
    bgRect.setAttribute("fill", "url(#ptGridMajorDark)");
    if (btn) btn.innerText = "Canvas: Dark";
  }
  renderCanvas();
}

function getLinkParallelOffset(link, allLinks) {
  if (!link || !allLinks) return { offset: 0, index: 0, count: 1 };
  const minId = Math.min(link.source_id, link.target_id);
  const maxId = Math.max(link.source_id, link.target_id);
  const siblings = allLinks.filter(
    (l) => Math.min(l.source_id, l.target_id) === minId && Math.max(l.source_id, l.target_id) === maxId
  );
  if (siblings.length <= 1) return { offset: 0, index: 0, count: 1 };
  const idx = siblings.findIndex((l) => l.id === link.id);
  const count = siblings.length;
  const offset = ((idx >= 0 ? idx : 0) - (count - 1) / 2) * 14;
  return { offset, index: Math.max(0, idx), count };
}

async function loadCanvasTopology() {
  try {
    const res = await fetch("/api/topology/canvas");
    const data = await res.json();
    canvasNodes = data.nodes || [];
    canvasLinks = data.links || [];
    canvasZones = data.zones || [];

    // Load-time clamping + collision-avoidance pass so even previously saved DB coords stay inside rooms
    const wasClamped = clampAllNodesToZones(canvasNodes, canvasZones);
    const hadOverlap = resolveNodeCollisions(canvasNodes, canvasZones, 20);
    renderCanvas();

    if (wasClamped || hadOverlap) {
      canvasNodes.forEach((n) => {
        fetch("/api/topology/device-position", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ device_id: n.id, x: Math.round(n.x), y: Math.round(n.y) })
        }).catch(() => {});
      });
    }

    const linksCountEl = document.getElementById("sidebar-links-count");
    if (linksCountEl) linksCountEl.innerText = canvasLinks.length;

    const emptyOverlay = document.getElementById("pt-empty-overlay");
    if (emptyOverlay) emptyOverlay.classList.toggle("hidden", canvasNodes.length > 0);
  } catch (err) {
    console.error("Error loading canvas topology:", err);
  }
}

function ptTrianglePoints(cx, cy, angleRad, size = 5) {
  const tipX = cx + Math.cos(angleRad) * size;
  const tipY = cy + Math.sin(angleRad) * size;
  const base1X = cx + Math.cos(angleRad + 2.35) * size;
  const base1Y = cy + Math.sin(angleRad + 2.35) * size;
  const base2X = cx + Math.cos(angleRad - 2.35) * size;
  const base2Y = cy + Math.sin(angleRad - 2.35) * size;
  return `${tipX.toFixed(1)},${tipY.toFixed(1)} ${base1X.toFixed(1)},${base1Y.toFixed(1)} ${base2X.toFixed(1)},${base2Y.toFixed(1)}`;
}

function getNodePortAnchor(node, angle, fanIndex = 0, perpOffset = 0, distScale = 1) {
  if (!node) return { x: 0, y: 0 };
  const type = (node.device_type || "").toLowerCase();
  let rx = 22;
  let ry = 18;
  if (type === "router") {
    rx = 24;
    ry = 14;
  } else if (type === "server") {
    rx = 16;
    ry = 22;
  } else if (type === "switch" || type === "l3_switch") {
    rx = 24;
    ry = 16;
  } else if (type === "pc" || type === "laptop") {
    rx = 20;
    ry = 16;
  }

  const cosA = Math.cos(angle);
  const sinA = Math.sin(angle);
  const edgeX = cosA * rx * distScale;
  const edgeY = sinA * ry * distScale;

  const portStagger = ((fanIndex % 5) - 2) * 5;
  const totalPerp = (perpOffset || 0) + portStagger;
  const perpX = -sinA * totalPerp;
  const perpY = cosA * totalPerp;

  return {
    x: node.x + edgeX + perpX,
    y: node.y + edgeY + perpY
  };
}

function computeLinkGeometry(src, tgt, perpOffset = 0, fanIndex = 0) {
  const dx = tgt.x - src.x;
  const dy = tgt.y - src.y;
  const dist = Math.hypot(dx, dy) || 1;
  const angle = Math.atan2(dy, dx);

  const nx = -dy / dist;
  const ny = dx / dist;

  const distScale = dist < 65 ? Math.max(0.2, dist / 65) : 1;
  const srcAnchor = getNodePortAnchor(src, angle, fanIndex, perpOffset, distScale);
  const tgtAnchor = getNodePortAnchor(tgt, angle + Math.PI, fanIndex, -perpOffset, distScale);

  const lineX1 = srcAnchor.x;
  const lineY1 = srcAnchor.y;
  const lineX2 = tgtAnchor.x;
  const lineY2 = tgtAnchor.y;

  const lineDx = lineX2 - lineX1;
  const lineDy = lineY2 - lineY1;
  const lineDist = Math.hypot(lineDx, lineDy) || 1;

  // Clear downward hostname + IP label stacks beneath nodes before placing port labels
  const srcDown = dy > 18;
  const tgtDown = dy < -18;
  const frac1 = srcDown ? Math.min(0.45, Math.max(0.30, 42 / lineDist)) : Math.min(0.28, Math.max(0.16, 22 / lineDist));
  const frac2 = tgtDown
    ? Math.max(0.55, 1 - Math.min(0.45, Math.max(0.30, 42 / lineDist)))
    : Math.max(0.72, 1 - Math.min(0.28, Math.max(0.16, 22 / lineDist)));

  // Push labels slightly outward from forked cables so branching port names never overlap
  const fanSign = (dx >= 0 && dy >= 0) || (dx < 0 && dy < 0) ? -1 : 1;
  const labelFanNx = nx * fanSign;
  const labelFanNy = ny * fanSign;
  const sideOffset = (Math.abs(dy) > 15 ? 11 : 0) + (fanIndex % 2 === 1 ? 6 : 0);

  const t1x = lineX1 + lineDx * frac1 + labelFanNx * sideOffset;
  const t1y = lineY1 + lineDy * frac1 + labelFanNy * sideOffset - (Math.abs(dy) <= 15 ? 9 : 0);
  const t2x = lineX1 + lineDx * frac2 - labelFanNx * sideOffset;
  const t2y = lineY1 + lineDy * frac2 - labelFanNy * sideOffset - (Math.abs(dy) <= 15 ? 9 : 0);

  const triFrac1 = srcDown ? Math.min(0.30, Math.max(0.20, 30 / lineDist)) : 0.14;
  const triFrac2 = tgtDown ? Math.max(0.70, 1 - Math.min(0.30, Math.max(0.20, 30 / lineDist))) : 0.86;

  return {
    angle,
    lineX1,
    lineY1,
    lineX2,
    lineY2,
    p1x: lineX1 + lineDx * triFrac1,
    p1y: lineY1 + lineDy * triFrac1,
    p2x: lineX1 + lineDx * triFrac2,
    p2y: lineY1 + lineDy * triFrac2,
    t1x,
    t1y,
    t2x,
    t2y
  };
}

function buildNodeIconSvg(typeLower, isLight) {
  const plateBg = isLight ? "rgba(15,23,42,0.06)" : "rgba(255,255,255,0.04)";
  let iconHtml = `<ellipse cx="0" cy="14" rx="22" ry="6" fill="${plateBg}"/>`;

  if (typeLower === "router") {
    iconHtml += `
      <path d="M-23,-4 L-23,8 A23,10 0 0,0 23,8 L23,-4 Z" fill="#0369a1" stroke="#0c4a6e" stroke-width="1.3"/>
      <ellipse cx="0" cy="-4" rx="23" ry="10" fill="#0284c7" stroke="#bae6fd" stroke-width="1.3"/>
      <path d="M-10 -6 L-4 -6 M-10 -6 L-7 -8.5 M-10 -6 L-7 -3.5" stroke="#ffffff" stroke-width="1.7" stroke-linecap="round"/>
      <path d="M10 -2 L4 -2 M10 -2 L7 0.5 M10 -2 L7 -4.5" stroke="#ffffff" stroke-width="1.7" stroke-linecap="round"/>
      <path d="M-6 0 L-6 -3.5 M-6 0 L-8.5 -1.8 M-6 0 L-3.5 -1.8" stroke="#ffffff" stroke-width="1.6" stroke-linecap="round"/>
      <path d="M6 -8 L6 -4.5 M6 -8 L8.5 -6.2 M6 -8 L3.5 -6.2" stroke="#ffffff" stroke-width="1.6" stroke-linecap="round"/>
    `;
  } else if (typeLower === "l3_switch") {
    iconHtml += `
      <rect x="-20" y="-16" width="40" height="32" rx="3" fill="#0284c7" stroke="#0c4a6e" stroke-width="1.4"/>
      <circle cx="0" cy="0" r="9.5" fill="#0369a1" stroke="#bae6fd" stroke-width="1.2"/>
      <path d="M-12 0 L12 0 M0 -12 L0 12 M-8 -8 L8 8 M-8 8 L8 -8" stroke="#ffffff" stroke-width="1.5"/>
    `;
  } else if (typeLower === "pc") {
    iconHtml += `
      <rect x="-21" y="-17" width="28" height="20" rx="1.5" fill="#1e293b" stroke="#0284c7" stroke-width="1.5"/>
      <rect x="-17.5" y="-13.5" width="21" height="13" fill="#38bdf8"/>
      <path d="M-10 4 L-4 4 L-2 9 L-12 9 Z" fill="#64748b"/>
      <rect x="-14" y="9" width="14" height="2.5" fill="#475569"/>
      <rect x="10" y="-13" width="9" height="25" rx="1" fill="#1e293b" stroke="#475569" stroke-width="1.2"/>
      <circle cx="14.5" cy="-7" r="1.4" fill="#16a34a"/>
    `;
  } else if (typeLower === "laptop") {
    iconHtml += `
      <rect x="-15" y="-15" width="30" height="18" rx="1.5" fill="#1e293b" stroke="#0284c7" stroke-width="1.5"/>
      <rect x="-12" y="-12" width="24" height="12" fill="#38bdf8"/>
      <polygon points="-18,4 18,4 22,12 -22,12" fill="#475569" stroke="#64748b" stroke-width="1.1"/>
    `;
  } else if (typeLower === "server") {
    iconHtml += `
      <rect x="-13" y="-19" width="26" height="38" rx="2" fill="#1e293b" stroke="#059669" stroke-width="1.5"/>
      <line x1="-8" y1="-11" x2="8" y2="-11" stroke="#34d399" stroke-width="1.8"/>
      <line x1="-8" y1="-4" x2="8" y2="-4" stroke="#34d399" stroke-width="1.8"/>
      <line x1="-8" y1="3" x2="8" y2="3" stroke="#64748b" stroke-width="1.8"/>
      <circle cx="5.5" cy="11" r="2" fill="#16a34a"/>
    `;
  } else {
    iconHtml += `
      <polygon points="-23,-5 -14,-13 24,-13 15,-5" fill="#38bdf8" stroke="#0369a1" stroke-width="1.1"/>
      <rect x="-23" y="-5" width="38" height="17" rx="1" fill="#0284c7" stroke="#0c4a6e" stroke-width="1.3"/>
      <polygon points="15,-5 24,-13 24,4 15,12" fill="#0369a1" stroke="#0c4a6e" stroke-width="1.1"/>
      <path d="M-15 0 L7 0 M3 -2.5 L7 0 L3 2.5" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round"/>
      <path d="M7 6.5 L-15 6.5 M-11 4 L-15 6.5 L-11 9" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round"/>
    `;
  }
  return iconHtml;
}

function renderTopologyPreviewSvg(linksGroupId, nodesGroupId, nodesList, linksList, isLight, onNodeClickCb = null, zonesList = [], zonesGroupId = null, svgId = null) {
  const linksGroup = document.getElementById(linksGroupId);
  const nodesGroup = document.getElementById(nodesGroupId);
  if (!linksGroup || !nodesGroup) return;

  const targetSvg = svgId ? document.getElementById(svgId) : nodesGroup.ownerSVGElement;
  const vb = applySvgAutoViewBox(targetSvg, nodesList, zonesList, 1.0);
  renderTopologyZonesSvg(zonesGroupId, zonesList, isLight, vb.w, nodesList);

  linksGroup.innerHTML = "";
  nodesGroup.innerHTML = "";

  const isDense = nodesList.length > 26;
  const isUltraDense = nodesList.length > 65;
  const nodeScale = isUltraDense ? 0.56 : isDense ? 0.72 : 1.0;
  const hidePortLabels = linksList.length > 28;
  const triSize = isUltraDense ? 3.2 : isDense ? 4.0 : 5;

  const nodeMap = new Map(nodesList.map((n) => [n.id, n]));
  const textMainColor = isLight ? "#0f172a" : "#e2e8f0";
  const textSubColor = isLight ? "#475569" : "#94a3b8";
  const portTextColor = isLight ? "#1e293b" : "#cbd5e1";
  const portLabelClass = isLight ? "port-label-light" : "port-label-dark";

  linksList.forEach((link) => {
    const src = nodeMap.get(link.source_id);
    const tgt = nodeMap.get(link.target_id);
    if (!src || !tgt) return;

    let lightColor = "#16a34a";
    if (link.status === "WARNING") lightColor = "#d97706";
    if (link.status === "ERROR") lightColor = "#dc2626";

    let cableColor = isLight ? "#334155" : "#64748b";
    if (link.cable_type === "serial") cableColor = "#dc2626";
    if (link.cable_type === "fiber") cableColor = "#ea580c";
    if (link.status === "ERROR") cableColor = "#dc2626";

    let dashArray = "none";
    if (link.cable_type === "crossover") dashArray = "6,4";
    if (link.cable_type === "serial") dashArray = "4,3";

    const { offset: perpOffset, index: fanIdx } = getLinkParallelOffset(link, linksList);
    const geom = computeLinkGeometry(src, tgt, perpOffset, fanIdx);

    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", geom.lineX1);
    line.setAttribute("y1", geom.lineY1);
    line.setAttribute("x2", geom.lineX2);
    line.setAttribute("y2", geom.lineY2);
    line.setAttribute("stroke", cableColor);
    line.setAttribute("stroke-width", isUltraDense ? "1.15" : (link.cable_type === "serial" ? "2.4" : "1.8"));
    if (dashArray !== "none") line.setAttribute("stroke-dasharray", dashArray);
    const tri1 = document.createElementNS("http://www.w3.org/2000/svg", "polygon");
    tri1.setAttribute("points", ptTrianglePoints(geom.p1x, geom.p1y, geom.angle, triSize));
    tri1.setAttribute("fill", lightColor);
    tri1.setAttribute("stroke", isLight ? "#f6f8fb" : "#0e131b");
    tri1.setAttribute("stroke-width", isUltraDense ? "0.6" : "1");

    const tri2 = document.createElementNS("http://www.w3.org/2000/svg", "polygon");
    tri2.setAttribute("points", ptTrianglePoints(geom.p2x, geom.p2y, geom.angle + Math.PI, triSize));
    tri2.setAttribute("fill", lightColor);
    tri2.setAttribute("stroke", isLight ? "#f6f8fb" : "#0e131b");
    tri2.setAttribute("stroke-width", isUltraDense ? "0.6" : "1");

    linksGroup.appendChild(line);
    linksGroup.appendChild(tri1);
    linksGroup.appendChild(tri2);

    if (!hidePortLabels) {
      const text1 = document.createElementNS("http://www.w3.org/2000/svg", "text");
      text1.setAttribute("x", geom.t1x);
      text1.setAttribute("y", geom.t1y);
      text1.setAttribute("fill", portTextColor);
      text1.setAttribute("class", portLabelClass);
      text1.setAttribute("font-size", "9px");
      text1.setAttribute("font-weight", "600");
      text1.setAttribute("font-family", "IBM Plex Mono, monospace");
      text1.setAttribute("text-anchor", "middle");
      text1.textContent = (link.source_port || "").replace("GigabitEthernet", "Gi").replace("FastEthernet", "Fa").replace("Serial", "Se");

      const text2 = document.createElementNS("http://www.w3.org/2000/svg", "text");
      text2.setAttribute("x", geom.t2x);
      text2.setAttribute("y", geom.t2y);
      text2.setAttribute("fill", portTextColor);
      text2.setAttribute("class", portLabelClass);
      text2.setAttribute("font-size", "9px");
      text2.setAttribute("font-weight", "600");
      text2.setAttribute("font-family", "IBM Plex Mono, monospace");
      text2.setAttribute("text-anchor", "middle");
      text2.textContent = (link.target_port || "").replace("GigabitEthernet", "Gi").replace("FastEthernet", "Fa").replace("Serial", "Se");

      linksGroup.appendChild(text1);
      linksGroup.appendChild(text2);
    }
  });

  nodesList.forEach((node) => {
    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
    g.setAttribute("transform", nodeScale !== 1.0 ? `translate(${node.x}, ${node.y}) scale(${nodeScale})` : `translate(${node.x}, ${node.y})`);
    g.setAttribute("class", "cursor-pointer select-none");

    const typeLower = (node.device_type || "switch").toLowerCase();
    const isEndHost = typeLower === "pc" || typeLower === "laptop";
    const iconHtml = buildNodeIconSvg(typeLower, isLight);
    const statusFill = node.status === "online" ? "#16a34a" : "#dc2626";
    const statusDot = `<circle cx="19" cy="-14" r="3.5" fill="${statusFill}" stroke="${isLight ? "#f6f8fb" : "#0e131b"}" stroke-width="1.3"/>`;
    const aiBadge = (node.has_ai_config && !isUltraDense)
      ? `<rect x="-24" y="-19" width="13" height="10" rx="2" fill="#0f172a" stroke="#38bdf8" stroke-width="0.9"/><text x="-17.5" y="-12" fill="#7dd3fc" font-size="6.5px" font-weight="700" font-family="IBM Plex Mono, monospace" text-anchor="middle">AI</text>`
      : "";
    const showName = !isUltraDense || !isEndHost;
    const labelName = showName
      ? `<text x="0" y="29" fill="${textMainColor}" class="${portLabelClass}" font-size="${isDense ? "12px" : "11px"}" font-weight="600" text-anchor="middle" font-family="IBM Plex Sans, sans-serif">${escapeHtml(node.name)}</text>`
      : `<text x="0" y="28" fill="${textSubColor}" font-size="9px" font-weight="600" text-anchor="middle" font-family="IBM Plex Mono, monospace">${escapeHtml(node.name)}</text>`;
    const labelIp = (!isUltraDense)
      ? `<text x="0" y="40" fill="${textSubColor}" class="${portLabelClass}" font-size="9px" text-anchor="middle" font-family="IBM Plex Mono, monospace">${escapeHtml(node.ip)}</text>`
      : "";
    const titleTip = `<title>${escapeHtml(node.name)} (${escapeHtml(node.ip)}) · ${escapeHtml(node.role || node.device_type || "")}</title>`;

    g.innerHTML = titleTip + iconHtml + aiBadge + statusDot + labelName + labelIp;
    if (onNodeClickCb) g.addEventListener("click", () => onNodeClickCb(node));
    nodesGroup.appendChild(g);
  });
}

function renderCanvas() {
  const linksGroup = document.getElementById("svg-links-group");
  const nodesGroup = document.getElementById("svg-nodes-group");
  const packetsGroup = document.getElementById("svg-packets-group");
  if (!linksGroup || !nodesGroup) return;

  if (canvasZones && canvasZones.length > 0) {
    clampAllNodesToZones(canvasNodes, canvasZones);
  }
  const vb = applySvgAutoViewBox(document.getElementById("topology-svg"), canvasNodes, canvasZones, ptZoomScale);
  renderTopologyZonesSvg("svg-zones-group", canvasZones, isPtLightTheme, vb.w, canvasNodes);

  linksGroup.innerHTML = "";
  nodesGroup.innerHTML = "";
  if (packetsGroup) packetsGroup.innerHTML = "";

  const isDense = canvasNodes.length > 26;
  const isUltraDense = canvasNodes.length > 65;
  const nodeScale = isUltraDense ? 0.56 : isDense ? 0.72 : 1.0;
  const hidePortLabels = canvasLinks.length > 28;
  const triSize = isUltraDense ? 3.2 : isDense ? 4.0 : 5;

  const nodeMap = new Map(canvasNodes.map((n) => [n.id, n]));
  const textMainColor = isPtLightTheme ? "#0f172a" : "#e2e8f0";
  const textSubColor = isPtLightTheme ? "#475569" : "#94a3b8";
  const portTextColor = isPtLightTheme ? "#1e293b" : "#cbd5e1";
  const portLabelClass = isPtLightTheme ? "port-label-light" : "port-label-dark";

  canvasLinks.forEach((link) => {
    const src = nodeMap.get(link.source_id);
    const tgt = nodeMap.get(link.target_id);
    if (!src || !tgt) return;

    let lightColor = "#16a34a";
    if (link.status === "WARNING") lightColor = "#d97706";
    if (link.status === "ERROR") lightColor = "#dc2626";

    let cableColor = isPtLightTheme ? "#334155" : "#64748b";
    if (link.cable_type === "serial") cableColor = "#dc2626";
    if (link.cable_type === "fiber") cableColor = "#ea580c";
    if (link.status === "ERROR") cableColor = "#dc2626";

    let dashArray = "none";
    if (link.cable_type === "crossover") dashArray = "6,4";
    if (link.cable_type === "serial") dashArray = "4,3";

    const { offset: perpOffset, index: fanIdx } = getLinkParallelOffset(link, canvasLinks);
    const geom = computeLinkGeometry(src, tgt, perpOffset, fanIdx);

    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", geom.lineX1);
    line.setAttribute("y1", geom.lineY1);
    line.setAttribute("x2", geom.lineX2);
    line.setAttribute("y2", geom.lineY2);
    line.setAttribute("stroke", cableColor);
    line.setAttribute("stroke-width", isUltraDense ? "1.15" : (link.cable_type === "serial" ? "2.4" : "2"));
    if (dashArray !== "none") line.setAttribute("stroke-dasharray", dashArray);
    line.setAttribute("id", `link-line-${link.id}`);

    const hitLine = document.createElementNS("http://www.w3.org/2000/svg", "line");
    hitLine.setAttribute("x1", geom.lineX1);
    hitLine.setAttribute("y1", geom.lineY1);
    hitLine.setAttribute("x2", geom.lineX2);
    hitLine.setAttribute("y2", geom.lineY2);
    hitLine.setAttribute("stroke", "transparent");
    hitLine.setAttribute("stroke-width", "16");
    hitLine.setAttribute("class", "cursor-pointer");
    hitLine.setAttribute("id", `link-hit-${link.id}`);

    const tri1 = document.createElementNS("http://www.w3.org/2000/svg", "polygon");
    tri1.setAttribute("points", ptTrianglePoints(geom.p1x, geom.p1y, geom.angle, triSize));
    tri1.setAttribute("fill", lightColor);
    tri1.setAttribute("stroke", isPtLightTheme ? "#f6f8fb" : "#0e131b");
    tri1.setAttribute("stroke-width", isUltraDense ? "0.6" : "1");
    tri1.setAttribute("id", `link-light1-${link.id}`);

    const tri2 = document.createElementNS("http://www.w3.org/2000/svg", "polygon");
    tri2.setAttribute("points", ptTrianglePoints(geom.p2x, geom.p2y, geom.angle + Math.PI, triSize));
    tri2.setAttribute("fill", lightColor);
    tri2.setAttribute("stroke", isPtLightTheme ? "#f6f8fb" : "#0e131b");
    tri2.setAttribute("stroke-width", isUltraDense ? "0.6" : "1");
    tri2.setAttribute("id", `link-light2-${link.id}`);

    hitLine.addEventListener("mousemove", (e) => {
      const tooltip = document.getElementById("canvas-link-tooltip");
      const container = document.getElementById("canvas-container").getBoundingClientRect();
      const x = Math.min(e.clientX - container.left + 12, container.width - 260);
      const y = Math.min(e.clientY - container.top + 12, container.height - 130);
      const statusBadge = `<span class="px-1.5 py-0.5 rounded font-mono text-[10px] font-semibold border ${
        link.status === "UP" ? "border-emerald-700 bg-emerald-950/60 text-emerald-300" : link.status === "WARNING" ? "border-amber-700 bg-amber-950/60 text-amber-300" : "border-red-700 bg-red-950/60 text-red-300"
      }">${escapeHtml(link.status)}</span>`;
      const errorHtml = link.error_reason ? `<div class="p-1.5 rounded bg-red-950/50 border border-red-800/70 text-red-300 text-[10px] font-mono mt-1">${escapeHtml(link.error_reason)}</div>` : "";
      tooltip.innerHTML = `
        <div class="flex items-center justify-between gap-2 border-b border-[#232b3a] pb-1">
          <span class="font-semibold text-white text-[11px]">Link Inspection</span>
          ${statusBadge}
        </div>
        <div class="text-[11px] font-mono text-slate-300 space-y-0.5 pt-1">
          <div><span class="text-slate-500">Side A:</span> ${escapeHtml(link.source_name)} (${escapeHtml(link.source_port)})</div>
          <div><span class="text-slate-500">Side B:</span> ${escapeHtml(link.target_name)} (${escapeHtml(link.target_port)})</div>
          <div><span class="text-slate-500">Media:</span> ${escapeHtml(link.cable_type)} (${escapeHtml(link.link_speed)})</div>
        </div>
        ${errorHtml}
      `;
      tooltip.style.left = `${x}px`;
      tooltip.style.top = `${y}px`;
      tooltip.classList.remove("hidden");
    });

    hitLine.addEventListener("mouseleave", () => {
      document.getElementById("canvas-link-tooltip").classList.add("hidden");
    });

    hitLine.addEventListener("click", (e) => {
      e.stopPropagation();
      if (activePtTool === "delete") {
        fetch(`/api/topology/link/${link.id}`, {
          method: "DELETE",
          headers: { Authorization: `Bearer ${authToken}` }
        }).then(() => {
          logSimulationConsole(`Removed cable ${link.source_name} (${link.source_port}) <-> ${link.target_name} (${link.target_port})`);
          loadCanvasTopology();
        });
        return;
      }
      openLinkDetailsModal(link);
    });

    linksGroup.appendChild(line);
    linksGroup.appendChild(tri1);
    linksGroup.appendChild(tri2);
    if (!hidePortLabels) {
      const text1 = document.createElementNS("http://www.w3.org/2000/svg", "text");
      text1.setAttribute("x", geom.t1x);
      text1.setAttribute("y", geom.t1y);
      text1.setAttribute("fill", portTextColor);
      text1.setAttribute("class", portLabelClass);
      text1.setAttribute("font-size", "9px");
      text1.setAttribute("font-weight", "600");
      text1.setAttribute("font-family", "IBM Plex Mono, monospace");
      text1.setAttribute("text-anchor", "middle");
      text1.textContent = link.source_port.replace("GigabitEthernet", "Gi").replace("FastEthernet", "Fa").replace("Serial", "Se");
      text1.setAttribute("id", `link-text1-${link.id}`);

      const text2 = document.createElementNS("http://www.w3.org/2000/svg", "text");
      text2.setAttribute("x", geom.t2x);
      text2.setAttribute("y", geom.t2y);
      text2.setAttribute("fill", portTextColor);
      text2.setAttribute("class", portLabelClass);
      text2.setAttribute("font-size", "9px");
      text2.setAttribute("font-weight", "600");
      text2.setAttribute("font-family", "IBM Plex Mono, monospace");
      text2.setAttribute("text-anchor", "middle");
      text2.textContent = link.target_port.replace("GigabitEthernet", "Gi").replace("FastEthernet", "Fa").replace("Serial", "Se");
      text2.setAttribute("id", `link-text2-${link.id}`);

      linksGroup.appendChild(text1);
      linksGroup.appendChild(text2);
    }
    linksGroup.appendChild(hitLine);
  });

  canvasNodes.forEach((node) => {
    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
    g.setAttribute("transform", nodeScale !== 1.0 ? `translate(${node.x}, ${node.y}) scale(${nodeScale})` : `translate(${node.x}, ${node.y})`);
    g.setAttribute("class", "cursor-pointer select-none");
    g.setAttribute("id", `node-g-${node.id}`);
    g.setAttribute("data-scale", String(nodeScale));

    const typeLower = (node.device_type || "switch").toLowerCase();
    const isEndHost = typeLower === "pc" || typeLower === "laptop";
    const iconHtml = buildNodeIconSvg(typeLower, isPtLightTheme);

    const statusFill = node.status === "online" ? "#16a34a" : "#dc2626";
    const statusDot = `<circle cx="19" cy="-14" r="3.5" fill="${statusFill}" stroke="${isPtLightTheme ? "#f6f8fb" : "#0e131b"}" stroke-width="1.3"/>`;

    const aiBadge = (node.has_ai_config && !isUltraDense)
      ? `<rect x="-24" y="-19" width="13" height="10" rx="2" fill="#0f172a" stroke="#38bdf8" stroke-width="0.9"/><text x="-17.5" y="-12" fill="#7dd3fc" font-size="6.5px" font-weight="700" font-family="IBM Plex Mono, monospace" text-anchor="middle">AI</text>`
      : "";

    const showName = !isUltraDense || !isEndHost;
    const labelName = showName
      ? `<text x="0" y="29" fill="${textMainColor}" class="${portLabelClass}" font-size="${isDense ? "12px" : "11px"}" font-weight="600" text-anchor="middle" font-family="IBM Plex Sans, sans-serif">${escapeHtml(node.name)}</text>`
      : `<text x="0" y="28" fill="${textSubColor}" font-size="9px" font-weight="600" text-anchor="middle" font-family="IBM Plex Mono, monospace">${escapeHtml(node.name)}</text>`;
    const labelIp = (!isUltraDense)
      ? `<text x="0" y="40" fill="${textSubColor}" class="${portLabelClass}" font-size="9px" text-anchor="middle" font-family="IBM Plex Mono, monospace">${escapeHtml(node.ip)}</text>`
      : "";
    const titleTip = `<title>${escapeHtml(node.name)} (${escapeHtml(node.ip)}) · ${escapeHtml(node.role || node.device_type || "")}</title>`;

    g.innerHTML = titleTip + iconHtml + aiBadge + statusDot + labelName + labelIp;

    g.addEventListener("mousedown", (e) => {
      if (e.button !== 0) return;
      e.stopPropagation();
      if (activePtTool === "delete" || activePtTool === "pdu" || activePtTool === "cable") return;

      isDraggingNode = true;
      draggedNodeObj = node;
      dragStartMouse = { x: e.clientX, y: e.clientY };
      dragMovedDistance = 0;

      const coords = getCanvasCoordsFromEvent(e);
      dragStartPos = {
        offsetX: coords.x - node.x,
        offsetY: coords.y - node.y
      };
    });

    g.addEventListener("click", (e) => {
      e.stopPropagation();
      onCanvasNodeClick(e, node);
    });

    nodesGroup.appendChild(g);
  });
}

async function onCanvasNodeClick(e, node) {
  if (dragMovedDistance > 5) return;

  if (activePtTool === "delete") {
    await deleteDevice(node.id, node.name, true);
    logSimulationConsole(`Deleted device ${node.name}.`);
    return;
  }

  if (activePtTool === "pdu") {
    if (!pendingPduSource) {
      pendingPduSource = node;
      document.getElementById("pt-active-mode-hint").innerText = `PDU Source: ${node.name} — click target node`;
      logSimulationConsole(`PDU source selected: ${node.name} (${node.ip})`);
    } else {
      const src = pendingPduSource;
      pendingPduSource = null;
      setPtTool("select");
      await executePingFromCanvas(src, node);
    }
    return;
  }

  if (activePtTool === "cable") {
    showPortPickerPopover(e, node);
    return;
  }

  openPtDeviceModal(node.id, "config");
}

function showPortPickerPopover(e, node) {
  const pop = document.getElementById("pt-port-popover");
  const list = document.getElementById("pt-port-popover-list");
  const title = document.getElementById("pt-port-popover-title");
  const coords = getCanvasCoordsFromEvent(e);

  title.innerText = `${node.name} Interfaces`;
  list.innerHTML = "";

  const used = new Set(node.used_ports || []);
  (node.ports || []).forEach((p) => {
    const isUsed = used.has(p);
    const btn = document.createElement("button");
    btn.type = "button";
    btn.disabled = isUsed;
    btn.className = isUsed
      ? "w-full text-left px-2 py-1 rounded bg-[#0c1017] text-slate-600 cursor-not-allowed line-through text-[11px]"
      : "w-full text-left px-2 py-1 rounded bg-[#151c27] hover:bg-[#0284c7] text-slate-200 hover:text-white text-[11px] flex items-center justify-between";
    btn.innerHTML = `<span>${escapeHtml(p)}</span><span class="text-[9px] ${isUsed ? "text-slate-600" : "text-emerald-400"}">${isUsed ? "In Use" : "Free"}</span>`;
    btn.onclick = () => onPortChosenInPopover(node, p);
    list.appendChild(btn);
  });

  const container = document.getElementById("canvas-container");
  const left = Math.min(coords.x + 15, (container.clientWidth || 700) - 210);
  const top = Math.min(coords.y - 10, (container.clientHeight || 480) - 230);
  pop.style.left = `${Math.max(10, left)}px`;
  pop.style.top = `${Math.max(10, top)}px`;
  pop.classList.remove("hidden");
}

function hidePortPopover() {
  const pop = document.getElementById("pt-port-popover");
  if (pop) pop.classList.add("hidden");
}

async function onPortChosenInPopover(node, port) {
  hidePortPopover();
  if (!pendingCableSource) {
    pendingCableSource = { node, port };
    document.getElementById("pt-active-mode-hint").innerText = `Wiring ${node.name} (${port}) — click destination device`;
    const line = document.getElementById("svg-preview-cable");
    line.setAttribute("x1", node.x);
    line.setAttribute("y1", node.y);
    line.setAttribute("x2", node.x);
    line.setAttribute("y2", node.y);
    line.classList.remove("hidden");
  } else {
    const src = pendingCableSource;
    pendingCableSource = null;
    hidePreviewCable();
    if (src.node.id === node.id) {
      notify("Cannot connect a device to itself.", "warning");
      return;
    }
    await createTopologyLinkRequest(src.node.id, src.port, node.id, port, activeCableType);
    setPtTool("select");
  }
}

function hidePreviewCable() {
  const line = document.getElementById("svg-preview-cable");
  if (line) line.classList.add("hidden");
}

function initCanvasInteractions() {
  const container = document.getElementById("canvas-container");
  if (!container) return;

  container.addEventListener("mousemove", (e) => {
    if (pendingCableSource) {
      const coords = getCanvasCoordsFromEvent(e);
      const line = document.getElementById("svg-preview-cable");
      line.setAttribute("x2", coords.x);
      line.setAttribute("y2", coords.y);
    }

    if (!isDraggingNode || !draggedNodeObj) return;
    dragMovedDistance = Math.hypot(e.clientX - dragStartMouse.x, e.clientY - dragStartMouse.y);

    const bounds = computeSvgContentBounds(canvasNodes, canvasZones);
    const maxW = Math.max(bounds.x + bounds.w, 1800);
    const maxH = Math.max(bounds.y + bounds.h, 1100);
    const coords = getCanvasCoordsFromEvent(e);
    draggedNodeObj.x = Math.max(25, Math.min(maxW - 25, coords.x - dragStartPos.offsetX));
    draggedNodeObj.y = Math.max(25, Math.min(maxH - 25, coords.y - dragStartPos.offsetY));

    const g = document.getElementById(`node-g-${draggedNodeObj.id}`);
    const nScale = (g && g.getAttribute("data-scale")) || "1";
    if (g) g.setAttribute("transform", nScale !== "1" ? `translate(${draggedNodeObj.x}, ${draggedNodeObj.y}) scale(${nScale})` : `translate(${draggedNodeObj.x}, ${draggedNodeObj.y})`);
    updateConnectedLinks(draggedNodeObj);
  });

  const stopDrag = async () => {
    if (isDraggingNode && draggedNodeObj) {
      const moved = dragMovedDistance > 5;
      const node = draggedNodeObj;
      isDraggingNode = false;
      draggedNodeObj = null;
      if (moved) {
        // Enforce collision clearance so dropping does not overlap any other node
        resolveNodeCollisions(canvasNodes, canvasZones, 15);
        renderCanvas();
        try {
          await fetch("/api/topology/device-position", {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ device_id: node.id, x: Math.round(node.x), y: Math.round(node.y) })
          });
        } catch (err) {
          console.error("Failed saving position:", err);
        }
      }
    }
  };

  container.addEventListener("mouseup", stopDrag);
  container.addEventListener("mouseleave", stopDrag);
}

function updateConnectedLinks(node) {
  canvasLinks.forEach((link) => {
    if (link.source_id === node.id || link.target_id === node.id) {
      const src = canvasNodes.find((n) => n.id === link.source_id);
      const tgt = canvasNodes.find((n) => n.id === link.target_id);
      if (!src || !tgt) return;

      const line = document.getElementById(`link-line-${link.id}`);
      const hit = document.getElementById(`link-hit-${link.id}`);
      const l1 = document.getElementById(`link-light1-${link.id}`);
      const l2 = document.getElementById(`link-light2-${link.id}`);
      const t1 = document.getElementById(`link-text1-${link.id}`);
      const t2 = document.getElementById(`link-text2-${link.id}`);

      const { offset: perpOffset, index: fanIdx } = getLinkParallelOffset(link, canvasLinks);
      const geom = computeLinkGeometry(src, tgt, perpOffset, fanIdx);

      if (line) {
        line.setAttribute("x1", geom.lineX1);
        line.setAttribute("y1", geom.lineY1);
        line.setAttribute("x2", geom.lineX2);
        line.setAttribute("y2", geom.lineY2);
      }
      if (hit) {
        hit.setAttribute("x1", geom.lineX1);
        hit.setAttribute("y1", geom.lineY1);
        hit.setAttribute("x2", geom.lineX2);
        hit.setAttribute("y2", geom.lineY2);
      }

      if (l1) l1.setAttribute("points", ptTrianglePoints(geom.p1x, geom.p1y, geom.angle));
      if (l2) l2.setAttribute("points", ptTrianglePoints(geom.p2x, geom.p2y, geom.angle + Math.PI));

      if (t1) { t1.setAttribute("x", geom.t1x); t1.setAttribute("y", geom.t1y); }
      if (t2) { t2.setAttribute("x", geom.t2x); t2.setAttribute("y", geom.t2y); }
    }
  });
}

function findNodeOwningZone(node, zones = []) {
  if (!node || !zones || zones.length === 0) return null;
  const innerZones = zones.filter((z) => {
    const area = Number(z.w || 0) * Number(z.h || 0);
    const lbl = (z.label || "").trim();
    return !(area > 350000 || /^(branch\s*[12]|building|campus|data\s*centers)/i.test(lbl));
  });
  if (innerZones.length === 0) return null;

  const info = typeof classifyDeviceZone === "function" ? classifyDeviceZone(node) : { region: "unknown" };
  let matched = null;

  if (info.region === "branch1" && info.dept && info.dept !== "Branch 1 Core") {
    const target = info.dept.toLowerCase();
    matched = innerZones.find((z) => {
      const zl = (z.label || "").toLowerCase();
      return zl === target || zl.includes(target) || target.includes(zl);
    });
  } else if (info.region === "branch2" && info.floor > 0) {
    matched = innerZones.find((z) => {
      const zl = (z.label || "").toLowerCase();
      return zl.includes(`floor ${info.floor}`) || zl.includes(`floor${info.floor}`) || zl === `f${info.floor}`;
    });
  } else if (info.region === "datacenter" && info.dc) {
    const target = info.dc.toLowerCase();
    matched = innerZones.find((z) => {
      const zl = (z.label || "").toLowerCase();
      return zl === target || zl.includes(target) || target.includes(zl);
    });
  } else if (info.region === "backbone") {
    matched = innerZones.find((z) => /backbone|we\/isp|\bwe\b/i.test(z.label || ""));
  }

  if (matched) return matched;

  // Fallback: smallest inner zone currently containing the node
  const containing = innerZones
    .filter((z) => node.x >= Number(z.x) && node.x <= Number(z.x) + Number(z.w) && node.y >= Number(z.y) && node.y <= Number(z.y) + Number(z.h))
    .sort((a, b) => (Number(a.w) * Number(a.h)) - (Number(b.w) * Number(b.h)));
  return containing.length > 0 ? containing[0] : null;
}

function clampNodeToZone(node, zone) {
  if (!node || !zone) return false;
  const oldX = node.x;
  const oldY = node.y;
  const zx = Number(zone.x);
  const zy = Number(zone.y);
  const zw = Number(zone.w);
  const zh = Number(zone.h);
  const minX = zx + 32;
  const maxX = zx + zw - 32;
  const minY = zy + 46; // Strictly below top title bar
  const maxY = zy + zh - 26;

  if (minX <= maxX) {
    node.x = Math.max(minX, Math.min(maxX, node.x));
  } else {
    node.x = zx + zw * 0.5;
  }
  if (minY <= maxY) {
    node.y = Math.max(minY, Math.min(maxY, node.y));
  } else {
    node.y = zy + zh * 0.5;
  }
  return Math.abs(node.x - oldX) > 0.5 || Math.abs(node.y - oldY) > 0.5;
}

function clampAllNodesToZones(nodes = canvasNodes, zones = canvasZones) {
  if (!nodes || nodes.length === 0 || !zones || zones.length === 0) return false;
  let changed = false;
  for (const n of nodes) {
    const z = findNodeOwningZone(n, zones);
    if (z && clampNodeToZone(n, z)) {
      changed = true;
    }
  }
  return changed;
}

function resolveNodeCollisions(nodes, zones = [], iterations = 30) {
  if (!nodes || nodes.length < 2) return false;

  const isDense = nodes.length > 26;
  const isUltraDense = nodes.length > 65;
  const minSepX = isUltraDense ? 56 : isDense ? 72 : 88;
  const minSepY = isUltraDense ? 50 : isDense ? 64 : 78;

  const nodeZoneMap = new Map();
  nodes.forEach((n) => {
    const z = findNodeOwningZone(n, zones);
    if (z) nodeZoneMap.set(n, z);
  });

  let hadAnyCollisions = false;

  for (let iter = 0; iter < iterations; iter++) {
    let maxDisplacement = 0;

    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const a = nodes[i];
        const b = nodes[j];

        let dx = b.x - a.x;
        let dy = b.y - a.y;

        if (Math.abs(dx) < 0.001 && Math.abs(dy) < 0.001) {
          dx = (i % 2 === 0 ? 1 : -1) * (18 + ((i * 7) % 25));
          dy = (j % 2 === 0 ? 1 : -1) * (18 + ((j * 11) % 25));
          hadAnyCollisions = true;
        }

        const absDx = Math.abs(dx);
        const absDy = Math.abs(dy);

        if (absDx < minSepX && absDy < minSepY) {
          hadAnyCollisions = true;
          const overlapX = minSepX - absDx;
          const overlapY = minSepY - absDy;

          const pushX = (overlapX / minSepX) * 0.5 * (dx >= 0 ? 1 : -1);
          const pushY = (overlapY / minSepY) * 0.5 * (dy >= 0 ? 1 : -1);

          const moveX = pushX * 16;
          const moveY = pushY * 14;

          a.x -= moveX;
          a.y -= moveY;
          b.x += moveX;
          b.y += moveY;

          maxDisplacement = Math.max(maxDisplacement, Math.hypot(moveX, moveY));
        }
      }
    }

    // Clamp every node strictly inside its owning room/zone (below 38px title bar)
    for (const n of nodes) {
      const owningZone = nodeZoneMap.get(n);
      if (owningZone) {
        clampNodeToZone(n, owningZone);
      }
      n.x = Math.max(45, Math.round(n.x * 10) / 10);
      n.y = Math.max(45, Math.round(n.y * 10) / 10);
    }

    if (maxDisplacement < 0.8) break;
  }

  return hadAnyCollisions;
}

function classifyDeviceZone(node) {
  const name = (node.name || "").toUpperCase();
  const role = (node.role || "").toUpperCase();
  const text = `${name} ${role}`;

  // 1. Data Centers (Bottom)
  const dcKeywords = [
    { key: "YOUTUBE", label: "youtube", rx: /(^|[^A-Z0-9])(YOUTUBE|YT)([^A-Z0-9]|$)/ },
    { key: "LINKEDIN", label: "linkedin", rx: /(^|[^A-Z0-9])(LINKEDIN|LI)([^A-Z0-9]|$)/ },
    { key: "INSTAGRAM", label: "instagram", rx: /(^|[^A-Z0-9])(INSTAGRAM|IG)([^A-Z0-9]|$)/ },
    { key: "FACEBOOK", label: "facebook", rx: /(^|[^A-Z0-9])(FACEBOOK|FB)([^A-Z0-9]|$)/ },
    { key: "WHATSAPP", label: "whatsapp", rx: /(^|[^A-Z0-9])(WHATSAPP|WA)([^A-Z0-9]|$)/ },
    { key: "GOOGLE", label: "google", rx: /(^|[^A-Z0-9])(GOOGLE|GG)([^A-Z0-9]|$)/ }
  ];
  for (const dc of dcKeywords) {
    if (dc.rx.test(text)) {
      return { region: "datacenter", dc: dc.label, order: dc.key };
    }
  }
  if (/(^|[^A-Z0-9])WE([^A-Z0-9]|$)/.test(text) && /(DATACENTER|DATA_CENTER|DC|SERVER)/.test(text)) {
    return { region: "datacenter", dc: "WE", order: "WE" };
  }
  if (/(^|[^A-Z0-9])(DATACENTER|DATA_CENTER|DC)([^A-Z0-9]|$)/.test(text)) {
    return { region: "datacenter", dc: "Data Center", order: "DC" };
  }

  // 2. Central WAN / Backbone / ISP
  const wanKeywords = ["WE", "ISP", "BACKBONE", "INTERNET", "WAN", "EDGE-CORE", "CENTRAL"];
  if (
    wanKeywords.some((kw) => new RegExp(`(^|[^A-Z0-9])${kw}([^A-Z0-9]|$)`).test(text)) &&
    !text.includes("B1") && !text.includes("BRANCH1") && !text.includes("B2") && !text.includes("BRANCH2")
  ) {
    return { region: "backbone", zone: "Backbone (WE/ISP)" };
  }

  // 3. Branch 2 (Right side, 4 floors)
  const isB2 = text.includes("BRANCH2") || text.includes("BRANCH 2") || /(^|[^A-Z0-9])B2([^A-Z0-9]|$)/.test(text);
  if (/(^|[^A-Z0-9])F1([^A-Z0-9]|$)|FLOOR\s*1/.test(text)) return { region: "branch2", floor: 1 };
  if (/(^|[^A-Z0-9])F2([^A-Z0-9]|$)|FLOOR\s*2/.test(text)) return { region: "branch2", floor: 2 };
  if (/(^|[^A-Z0-9])F3([^A-Z0-9]|$)|FLOOR\s*3/.test(text)) return { region: "branch2", floor: 3 };
  if (/(^|[^A-Z0-9])F4([^A-Z0-9]|$)|FLOOR\s*4/.test(text)) return { region: "branch2", floor: 4 };
  if (isB2) {
    return { region: "branch2", floor: 0 }; // Branch 2 Core
  }

  // 4. Branch 1 (Left side, 12 department rooms)
  const deptMap = [
    { key: "HR", name: "HR & accounting", rx: /(^|[^A-Z0-9])(HR|ACCOUNTING|ACC)([^A-Z0-9]|$)/ },
    { key: "OPS", name: "operation", rx: /(^|[^A-Z0-9])(OPERATION|OPERATIONS|OPS)([^A-Z0-9]|$)/ },
    { key: "IT", name: "IT & department", rx: /(^|[^A-Z0-9])(IT|TECH|SERVER_ROOM|IT_DEPT)([^A-Z0-9]|$)/ },
    { key: "PLAN", name: "planning & projects", rx: /(^|[^A-Z0-9])(PLANNING|PROJECTS|PLAN|PROJECT|PLN)([^A-Z0-9]|$)/ },
    { key: "MGMT", name: "management", rx: /(^|[^A-Z0-9])(MANAGEMENT|MGMT|MGT|EXECUTIVE|DIRECTOR)([^A-Z0-9]|$)/ },
    { key: "ENG", name: "ENG & design", rx: /(^|[^A-Z0-9])(ENG|ENGINEERING|DESIGN|DEV)([^A-Z0-9]|$)/ },
    { key: "MEET", name: "meetings & training", rx: /(^|[^A-Z0-9])(MEETINGS?|TRAINING|CONF|MTG)([^A-Z0-9]|$)/ },
    { key: "PR", name: "PR & customer service", rx: /(^|[^A-Z0-9])(PR|CUSTOMER|CUSTOMER_SERVICE)([^A-Z0-9]|$)/ },
    { key: "INV", name: "inventory", rx: /(^|[^A-Z0-9])(INVENTORY|INV|WAREHOUSE|LOGISTICS|STORE)([^A-Z0-9]|$)/ },
    { key: "SEC", name: "security", rx: /(^|[^A-Z0-9])(SECURITY|SEC|SOC|GUARD)([^A-Z0-9]|$)/ },
    { key: "SAFETY", name: "safety & quality", rx: /(^|[^A-Z0-9])(SAFETY|QUALITY|QA|HSE|SAF)([^A-Z0-9]|$)/ },
    { key: "MAINT", name: "maintenance & support", rx: /(^|[^A-Z0-9])(MAINTENANCE|MAINT|MNT|FACILITIES)([^A-Z0-9]|$)/ }
  ];
  for (const dept of deptMap) {
    if (dept.rx.test(text)) {
      return { region: "branch1", dept: dept.name };
    }
  }
  if (text.includes("BRANCH1") || text.includes("BRANCH 1") || /(^|[^A-Z0-9])B1([^A-Z0-9]|$)/.test(text)) {
    return { region: "branch1", dept: "Branch 1 Core" };
  }

  return { region: "unknown" };
}

function computeFloorPerimeterSlots(zx, zy, zw, zh, count, swNode) {
  if (count <= 0) return [];
  const padX = 35;
  const padY = 35;
  const x0 = zx + padX;
  const x1 = zx + zw - padX;
  const y0 = zy + padY;
  const y1 = zy + zh - padY;

  const slots = [];
  if (count <= 4) {
    const stepX = (x1 - x0) / Math.max(1, count - 1);
    for (let i = 0; i < count; i++) {
      const sx = count === 1 ? (x0 + x1) / 2 : x0 + i * stepX;
      slots.push({ x: sx, y: y1 - 10 });
    }
    return slots;
  }

  const perimeter = 2 * ((x1 - x0) + (y1 - y0));
  const step = perimeter / count;
  for (let i = 0; i < count; i++) {
    const dist = (i * step) % perimeter;
    const w = x1 - x0;
    const h = y1 - y0;
    let px, py;
    if (dist < w) {
      px = x0 + dist;
      py = y0;
    } else if (dist < w + h) {
      px = x1;
      py = y0 + (dist - w);
    } else if (dist < 2 * w + h) {
      px = x1 - (dist - (w + h));
      py = y1;
    } else {
      px = x0;
      py = y1 - (dist - (2 * w + h));
    }
    if (swNode && Math.hypot(px - swNode.x, py - swNode.y) < 65) {
      px += (px < (x0 + x1) / 2 ? 35 : -35);
      py += 35;
    }
    slots.push({ x: px, y: py });
  }
  return slots;
}

function arrangeFloorplanArchitecture(classified, links, zones, width = 1800, height = 1100) {
  // 1. Central Backbone / ISP Lane (x=770, y=40, w=170, h=680)
  const backboneItems = classified.filter((c) => c.info.region === "backbone");
  if (backboneItems.length > 0) {
    backboneItems.forEach((item, idx) => {
      item.node.x = 855;
      item.node.y = 130 + idx * 95;
    });
  }

  // 2. Branch 1 (Left outer box: x=30, y=40, w=720, h=680; 3x4 grid of 12 rooms, each 220x148)
  const b1Items = classified.filter((c) => c.info.region === "branch1");
  if (b1Items.length > 0) {
    const b1Core = b1Items.find(
      (c) => c.node.device_type === "router" || /CORE|RTR|WAN|R1|B1-/.test(c.node.name.toUpperCase())
    ) || b1Items[0];

    if (b1Core) {
      b1Core.node.x = 690;
      b1Core.node.y = 90;
    }

    const deptBuckets = new Map();
    b1Items.forEach((c) => {
      if (c === b1Core) return;
      const deptKey = c.info.dept || "General";
      if (!deptBuckets.has(deptKey)) deptBuckets.set(deptKey, []);
      deptBuckets.get(deptKey).push(c.node);
    });

    const deptList = Array.from(deptBuckets.entries());
    const cols = 3;

    deptList.forEach(([deptName, deptNodes], dIdx) => {
      const col = dIdx % cols;
      const row = Math.floor(dIdx / cols);

      const explicitZone = (zones || []).find((z) => {
        const zl = (z.label || "").toLowerCase();
        return zl.includes(deptName.toLowerCase()) || deptName.toLowerCase().includes(zl);
      });
      const cellX = explicitZone ? Number(explicitZone.x) : (45 + col * 235);
      const cellY = explicitZone ? Number(explicitZone.y) : (124 + row * 154);
      const cellW = explicitZone ? Number(explicitZone.w) : 220;
      const cellH = explicitZone ? Number(explicitZone.h) : 148;

      const sw = deptNodes.find((n) => n.device_type === "switch" || n.device_type === "l3_switch") || deptNodes[0];
      const others = deptNodes.filter((n) => n !== sw);

      if (sw) {
        sw.x = Math.round(cellX + cellW * 0.5);
        sw.y = Math.round(cellY + 56);
      }

      const pcCount = others.length;
      if (pcCount > 0) {
        const innerW = Math.max(60, cellW - 64);
        const pcSpacing = Math.min(72, innerW / Math.max(1, pcCount - 1 || 1));
        const startX = pcCount === 1 ? (cellX + cellW * 0.5) : (cellX + (cellW - (pcCount - 1) * pcSpacing) / 2);
        others.forEach((pc, pIdx) => {
          pc.x = Math.round(Math.max(cellX + 30, Math.min(cellX + cellW - 30, startX + pIdx * pcSpacing)));
          pc.y = Math.round(cellY + cellH - 30);
        });
      }
    });
  }

  // 3. Branch 2 (Right outer box: x=960, y=40, w=720, h=680; 4 stacked horizontal floors, each 690x150)
  const b2Items = classified.filter((c) => c.info.region === "branch2");
  if (b2Items.length > 0) {
    const b2Core = b2Items.find(
      (c) => c.info.floor === 0 && (c.node.device_type === "router" || /CORE|RTR|WAN|R2|B2-/.test(c.node.name.toUpperCase()))
    ) || b2Items.find((c) => c.node.device_type === "router") || b2Items.find((c) => c.info.floor === 0);

    if (b2Core) {
      b2Core.node.x = 1015;
      b2Core.node.y = 82;
    }

    const floorCells = {
      1: { x: 975, y: 104, w: 690, h: 150 },
      2: { x: 975, y: 264, w: 690, h: 150 },
      3: { x: 975, y: 424, w: 690, h: 150 },
      4: { x: 975, y: 584, w: 690, h: 150 }
    };

    [1, 2, 3, 4].forEach((fNum) => {
      const fNodes = b2Items.filter((c) => c.info.floor === fNum && c !== b2Core).map((c) => c.node);
      if (fNodes.length === 0) return;
      const explicitFloor = (zones || []).find((z) => {
        const zl = (z.label || "").toLowerCase();
        return zl.includes(`floor ${fNum}`) || zl.includes(`floor${fNum}`) || zl === `f${fNum}`;
      });
      const cell = explicitFloor
        ? { x: Number(explicitFloor.x), y: Number(explicitFloor.y), w: Number(explicitFloor.w), h: Number(explicitFloor.h) }
        : floorCells[fNum];

      const sw = fNodes.find((n) => n.device_type === "switch" || n.device_type === "l3_switch") || fNodes[0];
      const pcs = fNodes.filter((n) => n !== sw);

      // Corridor clearance: stagger Floor 3 switch inward so trunk cables from B2-CORE clear SW-F1
      const corridorOffset = fNum === 3 ? 105 : 65;
      if (sw) {
        sw.x = Math.round(cell.x + corridorOffset);
        sw.y = Math.round(cell.y + Math.max(52, cell.h * 0.56));
      }

      if (pcs.length > 0) {
        const startX = cell.x + Math.max(175, corridorOffset + 95);
        const endX = cell.x + cell.w - 38;
        const availW = Math.max(60, endX - startX);
        const stepX = pcs.length === 1 ? 0 : Math.min(105, availW / (pcs.length - 1));
        pcs.forEach((pc, idx) => {
          pc.x = Math.round(pcs.length === 1 ? (startX + endX) * 0.5 : (startX + idx * stepX));
          pc.y = Math.round(cell.y + Math.max(52, cell.h * 0.56));
        });
      }
    });
  }

  // 4. Bottom Data Centers (Outer box: x=30, y=750, w=1650, h=250; 6 DC boxes side-by-side, each 255x195)
  const dcItems = classified.filter((c) => c.info.region === "datacenter");
  if (dcItems.length > 0) {
    const dcMap = new Map();
    dcItems.forEach((c) => {
      const dcName = c.info.dc || "Data Center";
      if (!dcMap.has(dcName)) dcMap.set(dcName, []);
      dcMap.get(dcName).push(c.node);
    });

    const dcs = Array.from(dcMap.entries());
    const rightDcKeywords = ["FACEBOOK", "FB", "WHATSAPP", "WA", "GOOGLE", "GG"];
    const isRightDc = (name) => rightDcKeywords.some((k) => name.toUpperCase().includes(k));
    const orderedDcs = [
      ...dcs.filter(([name]) => !isRightDc(name)),
      ...dcs.filter(([name]) => isRightDc(name))
    ];

    const dcCount = orderedDcs.length;
    const dcBoxW = dcCount <= 6 ? 255 : Math.floor((1610 - (dcCount - 1) * 14) / dcCount);
    const dcGap = dcCount <= 6 ? 16 : 14;

    orderedDcs.forEach(([dcName, dcNodes], idx) => {
      const explicitDc = (zones || []).find((z) => {
        const zl = (z.label || "").toLowerCase();
        return zl.includes(dcName.toLowerCase()) || dcName.toLowerCase().includes(zl);
      });
      const cellX = explicitDc ? Number(explicitDc.x) : (50 + idx * (dcBoxW + dcGap));
      const cellY = explicitDc ? Number(explicitDc.y) : 808;
      const cellW = explicitDc ? Number(explicitDc.w) : dcBoxW;
      const cellH = explicitDc ? Number(explicitDc.h) : 195;
      const centerX = cellX + cellW * 0.5;
      const rowY = Math.round(cellY + Math.max(60, cellH * 0.52));

      const rtr = dcNodes.find((n) => n.device_type === "router" || n.device_type === "l3_switch");
      const srv = dcNodes.find((n) => n.device_type === "server");
      const others = dcNodes.filter((n) => n !== rtr && n !== srv);

      if (srv && rtr) {
        if (isRightDc(dcName)) {
          rtr.x = Math.round(centerX - 55);
          rtr.y = rowY;
          srv.x = Math.round(centerX + 55);
          srv.y = rowY;
        } else {
          srv.x = Math.round(centerX - 55);
          srv.y = rowY;
          rtr.x = Math.round(centerX + 55);
          rtr.y = rowY;
        }
      } else {
        dcNodes.forEach((node, nIdx) => {
          node.x = Math.round(cellX + (nIdx + 1) * (cellW / (dcNodes.length + 1)));
          node.y = rowY;
        });
      }

      others.forEach((node, oIdx) => {
        node.x = Math.round(centerX + (oIdx - (others.length - 1) / 2) * 58);
        node.y = Math.round(cellY + cellH - 30);
      });
    });
  }

  // 5. Synthesize unified non-overlapping architectural zones if canvasZones was empty
  if (!canvasZones || canvasZones.length === 0) {
    const synthZones = [
      { label: "Branch 1 (Departments)", x: 30, y: 60, w: 720, h: 680, color: "#0284c7" },
      { label: "Backbone (WE/ISP)", x: 770, y: 60, w: 170, h: 680, color: "#64748b" },
      { label: "Branch 2 (4 Floors)", x: 960, y: 60, w: 720, h: 680, color: "#0284c7" },
      { label: "Floor 1", x: 975, y: 104, w: 690, h: 150, color: "#38bdf8" },
      { label: "Floor 2", x: 975, y: 264, w: 690, h: 150, color: "#38bdf8" },
      { label: "Floor 3", x: 975, y: 424, w: 690, h: 150, color: "#38bdf8" },
      { label: "Floor 4", x: 975, y: 584, w: 690, h: 150, color: "#38bdf8" },
      { label: "Data Centers", x: 30, y: 768, w: 1650, h: 250, color: "#0f766e" }
    ];
    const b1RoomLabels = [
      "HR & accounting", "operation", "IT & department",
      "planning & projects", "management", "ENG & design",
      "meetings & training", "PR & customer service", "inventory",
      "security", "safety & quality", "maintenance & support"
    ];
    const b1Colors = [
      "#f59e0b", "#10b981", "#06b6d4", "#8b5cf6",
      "#3b82f6", "#ec4899", "#14b8a6", "#f97316",
      "#a855f7", "#ef4444", "#84cc16", "#6366f1"
    ];
    b1RoomLabels.forEach((lbl, rIdx) => {
      const col = rIdx % 3;
      const row = Math.floor(rIdx / 3);
      synthZones.push({
        label: lbl,
        x: 45 + col * 235,
        y: 124 + row * 154,
        w: 220,
        h: 148,
        color: b1Colors[rIdx % b1Colors.length]
      });
    });

    const defaultDcs = ["youtube", "linkedin", "instagram", "facebook", "whatsapp", "google"];
    const presentDcs = [];
    dcItems.forEach((c) => {
      const dcName = c.info.dc || "Data Center";
      if (!presentDcs.includes(dcName)) presentDcs.push(dcName);
    });
    const dcList = presentDcs.length > 0 ? presentDcs : defaultDcs;
    const rightDcKeywords = ["FACEBOOK", "FB", "WHATSAPP", "WA", "GOOGLE", "GG"];
    const isRightDc = (name) => rightDcKeywords.some((k) => name.toUpperCase().includes(k));
    const orderedDcNames = [
      ...dcList.filter((n) => !isRightDc(n)),
      ...dcList.filter((n) => isRightDc(n))
    ];
    const dcColors = ["#ec4899", "#0284c7", "#e11d48", "#2563eb", "#16a34a", "#f59e0b"];
    const dcBoxW = orderedDcNames.length <= 6 ? 255 : Math.floor((1610 - (orderedDcNames.length - 1) * 14) / orderedDcNames.length);
    const dcGap = orderedDcNames.length <= 6 ? 16 : 14;

    orderedDcNames.forEach((name, idx) => {
      synthZones.push({
        label: name,
        x: 50 + idx * (dcBoxW + dcGap),
        y: 808,
        w: dcBoxW,
        h: 195,
        color: dcColors[idx % dcColors.length]
      });
    });
    canvasZones = synthZones;
  }
}

function arrangeHierarchicalLayout(nodes, links, width = 1800, height = 1100) {
  const routers = nodes.filter((n) => n.device_type === "router");
  const l3sw = nodes.filter((n) => n.device_type === "l3_switch");
  const switches = nodes.filter((n) => n.device_type === "switch");
  const endHosts = nodes.filter((n) => ["pc", "laptop", "server"].includes(n.device_type));

  const canvasW = Math.max(width, Math.max(routers.length, switches.length, endHosts.length) * 110 + 120);

  routers.forEach((r, idx) => {
    r.x = Math.round((canvasW / (routers.length + 1)) * (idx + 1));
    r.y = 85;
  });

  const distLayer = l3sw.length > 0 ? l3sw : switches.slice(0, 2);
  distLayer.forEach((s, idx) => {
    s.x = Math.round((canvasW / (distLayer.length + 1)) * (idx + 1));
    s.y = 210;
  });

  const accessLayer = l3sw.length > 0 ? switches : switches.slice(2);
  accessLayer.forEach((s, idx) => {
    s.x = Math.round((canvasW / (accessLayer.length + 1)) * (idx + 1));
    s.y = 350;
  });

  const hostMapBySwitch = new Map();
  endHosts.forEach((h) => {
    const lk = links.find((l) => l.source_id === h.id || l.target_id === h.id);
    const peerId = lk ? (lk.source_id === h.id ? lk.target_id : lk.source_id) : null;
    const parent = accessLayer.find((s) => s.id === peerId) || distLayer.find((s) => s.id === peerId) || null;
    const parentId = parent ? parent.id : "unconnected";
    if (!hostMapBySwitch.has(parentId)) hostMapBySwitch.set(parentId, []);
    hostMapBySwitch.get(parentId).push(h);
  });

  accessLayer.forEach((sw) => {
    const cluster = hostMapBySwitch.get(sw.id) || [];
    if (cluster.length > 0) {
      const cWidth = Math.min(220, cluster.length * 75);
      const startX = sw.x - cWidth / 2 + 35;
      cluster.forEach((h, hIdx) => {
        h.x = Math.round(startX + hIdx * 75);
        h.y = cluster.length > 4 ? (hIdx % 2 === 0 ? 470 : 540) : 480;
      });
    }
  });

  const unconn = hostMapBySwitch.get("unconnected") || [];
  unconn.forEach((h, idx) => {
    h.x = Math.round((canvasW / (unconn.length + 1)) * (idx + 1));
    h.y = 480;
  });
}

function executeArchitecturalArrangement(nodes, links, zones) {
  if (!nodes || nodes.length === 0) return false;

  const width = 1800;
  const height = 1100;

  const classified = nodes.map((n) => ({
    node: n,
    info: classifyDeviceZone(n)
  }));

  const hasBranch1 = classified.some((c) => c.info.region === "branch1");
  const hasBranch2 = classified.some((c) => c.info.region === "branch2");
  const hasDataCenter = classified.some((c) => c.info.region === "datacenter");
  const hasBackbone = classified.some((c) => c.info.region === "backbone");

  const isArchitectural = hasBranch1 || hasBranch2 || hasDataCenter || hasBackbone;

  if (isArchitectural) {
    arrangeFloorplanArchitecture(classified, links, zones, width, height);
    return true;
  }

  arrangeHierarchicalLayout(nodes, links, width, height);
  return true;
}

async function autoArrangeCanvas() {
  if (canvasZones && canvasZones.length > 0) {
    try {
      const res = await fetch("/api/topology/arrange-zones", { method: "POST" });
      if (res.ok) {
        await loadCanvasTopology();
      }
    } catch (e) {
      console.warn("Backend arrange-zones endpoint fallback:", e);
    }
  }

  // Execute client-side architectural floorplan layout and collision-avoidance refinement
  executeArchitecturalArrangement(canvasNodes, canvasLinks, canvasZones);
  resolveNodeCollisions(canvasNodes, canvasZones, 35);

  renderCanvas();

  // Persist updated positions to backend for all canvas devices
  const savePromises = canvasNodes.map((n) =>
    fetch("/api/topology/device-position", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ device_id: n.id, x: Math.round(n.x), y: Math.round(n.y) })
    }).catch((err) => console.warn(`Failed saving position for ${n.name}:`, err))
  );
  await Promise.all(savePromises);

  logSimulationConsole("Arranged canvas in architectural layout (Branch 1 left, Branch 2 right 4 floors, Data Centers bottom) with zero cable overlap.");
  notify("Canvas auto-arranged in clean architectural layout.", "success");
}

async function createTopologyLinkRequest(srcId, srcPort, tgtId, tgtPort, cableType) {
  const res = await fetch("/api/topology/link", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${authToken}`
    },
    body: JSON.stringify({
      source_device_id: srcId,
      source_port: srcPort,
      target_device_id: tgtId,
      target_port: tgtPort,
      cable_type: cableType
    })
  });
  const data = await res.json();
  if (!res.ok) {
    logSimulationConsole(`[REJECTED] ${data.detail}`);
    notify(data.detail, "error");
    return { ok: false, detail: data.detail };
  }
  await loadCanvasTopology();
  loadAudit();
  const l = data.link;
  if (l.status === "ERROR") {
    logSimulationConsole(`[ERROR] ${l.source_device_name} (${l.source_port}) <-> ${l.target_device_name} (${l.target_port}): ${l.error_reason}`);
  } else if (l.status === "WARNING") {
    logSimulationConsole(`[WARN] ${l.source_device_name} (${l.source_port}) <-> ${l.target_device_name} (${l.target_port}): ${l.error_reason}`);
  } else {
    logSimulationConsole(`[UP] ${l.source_device_name} (${l.source_port}) <-> ${l.target_device_name} (${l.target_port}) [${l.cable_type}]`);
  }
  return { ok: true, link: l };
}

/* ----------------------------------------------------------------------------
 * Manual Connect Cable & Link Details Modals
 * -------------------------------------------------------------------------- */
function openConnectCableModal() {
  if (canvasNodes.length < 2) {
    notify("Place at least 2 devices on canvas first.", "warning");
    return;
  }
  const srcSelect = document.getElementById("cable-src-device");
  const tgtSelect = document.getElementById("cable-tgt-device");
  srcSelect.innerHTML = "";
  tgtSelect.innerHTML = "";
  canvasNodes.forEach((n) => {
    srcSelect.innerHTML += `<option value="${n.id}">${escapeHtml(n.name)} (${escapeHtml(n.ip)})</option>`;
    tgtSelect.innerHTML += `<option value="${n.id}">${escapeHtml(n.name)} (${escapeHtml(n.ip)})</option>`;
  });
  if (canvasNodes.length >= 2) tgtSelect.selectedIndex = 1;
  onCableSourceDeviceChanged();
  onCableTargetDeviceChanged();
  document.getElementById("cable-error-box").classList.add("hidden");
  document.getElementById("connectCableModal").classList.remove("hidden");
}

function closeConnectCableModal() {
  document.getElementById("connectCableModal").classList.add("hidden");
}

function onCableSourceDeviceChanged() {
  const srcId = parseInt(document.getElementById("cable-src-device").value, 10);
  const dev = canvasNodes.find((n) => n.id === srcId);
  const portSelect = document.getElementById("cable-src-port");
  portSelect.innerHTML = "";
  if (dev && dev.ports) dev.ports.forEach((p) => { portSelect.innerHTML += `<option value="${escapeHtml(p)}">${escapeHtml(p)}</option>`; });
}

function onCableTargetDeviceChanged() {
  const tgtId = parseInt(document.getElementById("cable-tgt-device").value, 10);
  const dev = canvasNodes.find((n) => n.id === tgtId);
  const portSelect = document.getElementById("cable-tgt-port");
  portSelect.innerHTML = "";
  if (dev && dev.ports) dev.ports.forEach((p) => { portSelect.innerHTML += `<option value="${escapeHtml(p)}">${escapeHtml(p)}</option>`; });
}

async function submitCreateLink() {
  const srcId = parseInt(document.getElementById("cable-src-device").value, 10);
  const srcPort = document.getElementById("cable-src-port").value;
  const tgtId = parseInt(document.getElementById("cable-tgt-device").value, 10);
  const tgtPort = document.getElementById("cable-tgt-port").value;
  const cableType = document.getElementById("cable-type-select").value;
  const errBox = document.getElementById("cable-error-box");
  errBox.classList.add("hidden");
  if (srcId === tgtId) {
    errBox.innerText = "Cannot connect a device to itself.";
    errBox.classList.remove("hidden");
    return;
  }
  const res = await createTopologyLinkRequest(srcId, srcPort, tgtId, tgtPort, cableType);
  if (!res.ok) {
    errBox.innerText = res.detail;
    errBox.classList.remove("hidden");
    return;
  }
  closeConnectCableModal();
}

function openLinkDetailsModal(link) {
  currentSelectedLink = link;
  const content = document.getElementById("link-modal-details-content");
  const statusColor = link.status === "UP" ? "text-emerald-400" : link.status === "WARNING" ? "text-amber-400" : "text-red-400";
  content.innerHTML = `
    <div class="p-3 nf-subpanel rounded space-y-1.5">
      <div class="flex justify-between"><span class="text-slate-400">Status</span><span class="font-semibold ${statusColor}">${escapeHtml(link.status)}</span></div>
      <div class="flex justify-between"><span class="text-slate-400">Media</span><span class="text-slate-200">${escapeHtml(link.cable_type)}</span></div>
      <div class="flex justify-between"><span class="text-slate-400">Bandwidth</span><span class="text-slate-200">${escapeHtml(link.link_speed)}</span></div>
    </div>
    <div class="p-3 nf-subpanel rounded space-y-1">
      <div><span class="text-slate-500">End A:</span> <span class="text-white">${escapeHtml(link.source_name)}</span> (${escapeHtml(link.source_port)})</div>
      <div><span class="text-slate-500">End B:</span> <span class="text-white">${escapeHtml(link.target_name)}</span> (${escapeHtml(link.target_port)})</div>
    </div>
    ${link.error_reason ? `<div class="p-2.5 rounded bg-red-950/40 border border-red-800/70 text-red-300 text-xs">${escapeHtml(link.error_reason)}</div>` : ""}
  `;
  document.getElementById("linkDetailsModal").classList.remove("hidden");
}

function closeLinkDetailsModal() {
  document.getElementById("linkDetailsModal").classList.add("hidden");
  currentSelectedLink = null;
}

async function deleteCurrentSelectedLink() {
  if (!currentSelectedLink) return;
  const id = currentSelectedLink.id;
  await fetch(`/api/topology/link/${id}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${authToken}` }
  });
  closeLinkDetailsModal();
  await loadCanvasTopology();
  loadAudit();
  logSimulationConsole(`Disconnected link #${id}.`);
}

/* ----------------------------------------------------------------------------
 * Ping / Simple PDU Simulation & Realtime Table
 * -------------------------------------------------------------------------- */
function openPingModal() {
  if (canvasNodes.length < 2) {
    notify("Place at least 2 devices first.", "warning");
    return;
  }
  const srcSelect = document.getElementById("ping-src-device");
  const tgtSelect = document.getElementById("ping-tgt-device");
  srcSelect.innerHTML = "";
  tgtSelect.innerHTML = "";
  canvasNodes.forEach((n) => {
    srcSelect.innerHTML += `<option value="${n.id}">${escapeHtml(n.name)} (${escapeHtml(n.ip)})</option>`;
    tgtSelect.innerHTML += `<option value="${n.id}">${escapeHtml(n.name)} (${escapeHtml(n.ip)})</option>`;
  });
  if (canvasNodes.length >= 2) tgtSelect.selectedIndex = 1;
  document.getElementById("pingModal").classList.remove("hidden");
}

function closePingModal() {
  document.getElementById("pingModal").classList.add("hidden");
}

async function submitPingSimulation() {
  const srcId = parseInt(document.getElementById("ping-src-device").value, 10);
  const tgtId = parseInt(document.getElementById("ping-tgt-device").value, 10);
  closePingModal();
  const srcNode = canvasNodes.find((n) => n.id === srcId);
  const tgtNode = canvasNodes.find((n) => n.id === tgtId);
  await executePingFromCanvas(srcNode, tgtNode);
}

async function executePingFromCanvas(srcNode, tgtNode) {
  if (!srcNode || !tgtNode) return;
  logSimulationConsole(`PDU ICMP: ${srcNode.name} (${srcNode.ip}) -> ${tgtNode.name} (${tgtNode.ip})`);
  try {
    const res = await fetch("/api/topology/ping", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${authToken}` },
      body: JSON.stringify({ source_id: srcNode.id, target_id: tgtNode.id })
    });
    const data = await res.json();
    const statusEl = document.getElementById("pdu-last-status");
    if (statusEl) {
      statusEl.innerHTML = data.success
        ? '<span class="text-emerald-400 font-semibold">Successful</span>'
        : '<span class="text-red-400 font-semibold">Failed</span>';
    }

    if (data.packets) data.packets.forEach((p) => logSimulationConsole(`  ${p}`));
    logSimulationConsole(`  Result: ${data.message}`);

    appendPduScenarioRow(srcNode.name, tgtNode.name, data.success ? "Successful" : "Failed");
    if (data.path && data.path.length > 1) animatePacketPath(data.path, data.success);
  } catch (err) {
    logSimulationConsole("Ping simulation request failed.");
  }
}

function appendPduScenarioRow(srcName, tgtName, statusText) {
  const tbody = document.getElementById("pt-pdu-table-body");
  if (!tbody) return;
  if (tbody.innerText.includes("No PDUs")) tbody.innerHTML = "";
  const timeStr = new Date().toLocaleTimeString();
  const badge = statusText === "Successful"
    ? '<span class="text-emerald-400 font-semibold">OK</span>'
    : '<span class="text-red-400 font-semibold">FAIL</span>';
  const row = `<tr class="hover:bg-[#161c28]"><td class="px-2 py-1 text-slate-500 tabular-nums">${timeStr}</td><td class="px-2 py-1">${badge}</td><td class="px-2 py-1 text-slate-200 font-semibold">${escapeHtml(srcName)}</td><td class="px-2 py-1 text-slate-200 font-semibold">${escapeHtml(tgtName)}</td><td class="px-2 py-1 text-sky-400">ICMP</td></tr>`;
  tbody.innerHTML = row + tbody.innerHTML;
}

function clearPduHistory() {
  const tbody = document.getElementById("pt-pdu-table-body");
  if (tbody) tbody.innerHTML = '<tr><td colspan="5" class="px-2 py-4 text-center text-slate-500">No PDUs transmitted yet.</td></tr>';
}

function animatePacketPath(pathNodeIds, isSuccess, packetsGroupId = "svg-packets-group", nodesList = null) {
  const packetsGroup = document.getElementById(packetsGroupId);
  if (!packetsGroup) return;
  packetsGroup.innerHTML = "";

  const nodeMap = new Map((nodesList || canvasNodes).map((n) => [n.id, n]));
  const pathPoints = pathNodeIds.map((id) => nodeMap.get(id)).filter(Boolean);
  if (pathPoints.length < 2) return;

  const envG = document.createElementNS("http://www.w3.org/2000/svg", "g");
  envG.setAttribute("transform", `translate(${pathPoints[0].x}, ${pathPoints[0].y})`);
  const fill = isSuccess ? "#16a34a" : "#dc2626";
  envG.innerHTML = `
    <rect x="-10" y="-7" width="20" height="14" rx="1.5" fill="${fill}" stroke="#ffffff" stroke-width="1.5"/>
    <path d="M-9 -6 L0 1.5 L9 -6" fill="none" stroke="#ffffff" stroke-width="1.4"/>
  `;
  packetsGroup.appendChild(envG);

  let step = 0;
  const totalSteps = pathPoints.length - 1;
  let progress = 0;

  function stepAnimation() {
    if (step >= totalSteps) {
      setTimeout(() => envG.remove(), 750);
      return;
    }
    const pCurrent = pathPoints[step];
    const pNext = pathPoints[step + 1];
    progress += 0.045;
    if (progress >= 1) { progress = 0; step++; }
    if (step >= totalSteps) {
      envG.setAttribute("transform", `translate(${pNext.x}, ${pNext.y})`);
      setTimeout(() => envG.remove(), 750);
      return;
    }
    const currX = pathPoints[step].x + (pathPoints[step + 1].x - pathPoints[step].x) * progress;
    const currY = pathPoints[step].y + (pathPoints[step + 1].y - pathPoints[step].y) * progress;
    envG.setAttribute("transform", `translate(${currX}, ${currY})`);
    requestAnimationFrame(stepAnimation);
  }
  requestAnimationFrame(stepAnimation);
}

function logSimulationConsole(msg) {
  const consoleEl = document.getElementById("pdu-console-output");
  if (!consoleEl) return;
  const time = new Date().toLocaleTimeString();
  const div = document.createElement("div");
  div.innerHTML = `<span class="text-slate-600 tabular-nums">[${time}]</span> ${escapeHtml(msg)}`;
  consoleEl.appendChild(div);
  consoleEl.scrollTop = consoleEl.scrollHeight;
}

/* ----------------------------------------------------------------------------
 * Packet Tracer Tabbed Device Inspector Modal
 * -------------------------------------------------------------------------- */
async function openPtDeviceModal(deviceId, initialTab = "config") {
  try {
    const res = await fetch(`/api/devices/${deviceId}/config`);
    if (!res.ok) return;
    const data = await res.json();
    const node = canvasNodes.find((n) => n.id === deviceId) || {};
    currentModalDevice = { id: deviceId, ...data, node };

    const dt = (data.device_type || "switch").toLowerCase();
    const opts = data.options || {};

    document.getElementById("pt-dev-modal-title").innerText = data.device_name;
    document.getElementById("pt-dev-modal-type-badge").innerText = dt.toUpperCase();
    document.getElementById("pt-dev-modal-subtitle").innerText = `${node.role || dt} — IPv4: ${data.ip || node.ip}`;

    document.getElementById("pt-edit-name").value = data.device_name;
    document.getElementById("pt-edit-ip").value = data.ip || node.ip || "";
    document.getElementById("pt-edit-mask").value = opts.subnet_mask || "255.255.255.0";
    document.getElementById("pt-edit-gw").value = opts.default_gateway || opts.gateway || "";
    document.getElementById("pt-edit-dns").value = opts.dns_server || opts.dns || "8.8.8.8";
    document.getElementById("pt-fullcfg-textarea").value = data.running_config || "";

    const portsDiv = document.getElementById("pt-edit-ports-list");
    const devLinks = canvasLinks.filter((l) => l.source_id === deviceId || l.target_id === deviceId);
    if (devLinks.length === 0) {
      portsDiv.innerHTML = '<div class="text-slate-500">No cables connected to this device.</div>';
    } else {
      portsDiv.innerHTML = devLinks.map((l) => {
        const isSrc = l.source_id === deviceId;
        const myPort = isSrc ? l.source_port : l.target_port;
        const peer = isSrc ? `${l.target_name} (${l.target_port})` : `${l.source_name} (${l.source_port})`;
        const badge = l.status === "UP" ? "text-emerald-400" : l.status === "WARNING" ? "text-amber-400" : "text-red-400";
        return `<div class="flex justify-between p-1.5 rounded bg-[#111620] border border-[#232b3a]"><span><span class="text-sky-300 font-semibold">${escapeHtml(myPort)}</span> <-> ${escapeHtml(peer)}</span><span class="${badge} font-semibold">[${escapeHtml(l.status)}]</span></div>`;
      }).join("");
    }

    const isEnd = ["pc", "laptop", "server"].includes(dt);
    document.getElementById("pt-cli-prompt").innerText = isEnd ? `C:\\${data.device_name}>` : `${data.device_name}#`;
    document.getElementById("pt-cli-screen").innerText = isEnd
      ? `Workstation Command Prompt (${data.device_name})\nType 'ipconfig /all' or 'ping <ip>'.\n\n`
      : `Cisco IOS Terminal (${data.device_name})\nType '?' for supported commands.\n\n`;

    const quickCmdsDiv = document.getElementById("pt-cli-quick-cmds");
    if (quickCmdsDiv) {
      const quickCmds = isEnd
        ? ["ipconfig", "ipconfig /all", "arp -a"]
        : ["show running-config", "show ip interface brief", "show cdp neighbors", "show ip route", "show vlan brief"];
      quickCmdsDiv.innerHTML = "";
      quickCmds.forEach((cmd) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "px-2 py-1 rounded bg-[#161c28] hover:bg-[#1e2636] text-slate-300 border border-[#232b3a] font-mono text-[11px] transition-colors";
        btn.innerText = cmd;
        btn.onclick = () => runQuickCliCmd(cmd);
        quickCmdsDiv.appendChild(btn);
      });
    }

    switchPtModalTab(initialTab);
    document.getElementById("ptDeviceModal").classList.remove("hidden");
  } catch (err) {
    console.error("Failed opening device modal:", err);
  }
}

function closePtDeviceModal() {
  document.getElementById("ptDeviceModal").classList.add("hidden");
  currentModalDevice = null;
}

function switchPtModalTab(tabName) {
  document.querySelectorAll(".pt-modal-panel").forEach((p) => p.classList.add("hidden"));
  document.querySelectorAll(".pt-modal-tab").forEach((b) => {
    b.classList.remove("border-[#0ea5e9]", "text-white");
    b.classList.add("border-transparent", "text-slate-400");
  });
  document.getElementById(`pt-modal-tab-${tabName}`).classList.remove("hidden");
  const btn = document.getElementById(`pt-tab-btn-${tabName}`);
  btn.classList.add("border-[#0ea5e9]", "text-white");
  btn.classList.remove("border-transparent", "text-slate-400");
}

async function savePtDeviceBasicConfig() {
  if (!currentModalDevice) return;
  const res = await fetch(`/api/devices/${currentModalDevice.id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${authToken}` },
    body: JSON.stringify({
      name: document.getElementById("pt-edit-name").value.trim(),
      ip: document.getElementById("pt-edit-ip").value.trim(),
      subnet_mask: document.getElementById("pt-edit-mask").value.trim(),
      default_gateway: document.getElementById("pt-edit-gw").value.trim(),
      dns_server: document.getElementById("pt-edit-dns").value.trim()
    })
  });
  const data = await res.json();
  if (!res.ok) { notify(data.detail || "Save failed", "error"); return; }
  logSimulationConsole(`Updated ${data.name} (${data.ip}) and revalidated cables.`);
  notify(`Saved ${data.name} settings.`, "success");
  await loadCanvasTopology();
  await loadDevices();
  openPtDeviceModal(currentModalDevice.id, "config");
}

async function savePtFullConfig() {
  if (!currentModalDevice) return;
  const cfg = document.getElementById("pt-fullcfg-textarea").value;
  const res = await fetch(`/api/devices/${currentModalDevice.id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${authToken}` },
    body: JSON.stringify({ full_cli_config: cfg })
  });
  if (!res.ok) { notify("Failed applying configuration.", "error"); return; }
  logSimulationConsole(`Updated full config on ${currentModalDevice.device_name} and revalidated interfaces.`);
  notify("Running config saved to Golden Config.", "success");
  await loadCanvasTopology();
}

function copyPtFullConfig() {
  const box = document.getElementById("pt-fullcfg-textarea");
  if (!box) return;
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(box.value);
  } else {
    box.select();
    document.execCommand("copy");
  }
  notify("Device configuration copied.", "success");
}

async function deleteCurrentModalDevice() {
  if (!currentModalDevice) return;
  const devId = currentModalDevice.id;
  const name = currentModalDevice.device_name;
  if (!confirm(`Delete ${name} and all connected cables?`)) return;
  closePtDeviceModal();
  await deleteDevice(devId, name, true);
}

async function submitCliCommand() {
  if (!currentModalDevice) return;
  const input = document.getElementById("pt-cli-input");
  const cmd = input.value.trim();
  if (!cmd) return;
  input.value = "";
  await runQuickCliCmd(cmd);
}

async function runQuickCliCmd(cmd) {
  if (!currentModalDevice) return;
  const screen = document.getElementById("pt-cli-screen");
  const prompt = document.getElementById("pt-cli-prompt").innerText;
  screen.innerText += `${prompt} ${cmd}\n`;
  const res = await fetch(`/api/devices/${currentModalDevice.id}/cli`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ command: cmd })
  });
  const data = await res.json();
  screen.innerText += `${data.output}\n\n`;
  screen.scrollTop = screen.scrollHeight;
}

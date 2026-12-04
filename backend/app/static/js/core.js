/* ============================================================================
 * NetForge Studio — Core Platform State, Navigation, Devices & Automation Tabs
 * ============================================================================ */

let authToken = "";
let selectedType = "switch";
let telemetryChart = null;
let cachedDevices = [];
let cachedDriftEvents = [];
let currentConfigType = "switch";
let activeCategoryId = "all";
let activeWorkspaceId = null;
let cachedWorkspaces = [];

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function notify(message, tone = "info", durationMs = 4200) {
  const stack = document.getElementById("toast-stack");
  if (!stack) return;

  const tones = {
    success: "border-emerald-700/70 bg-[#0d1f16] text-emerald-200",
    warning: "border-amber-700/70 bg-[#21180b] text-amber-200",
    error: "border-red-700/70 bg-[#220e10] text-red-200",
    info: "border-[#2f3b52] bg-[#131924] text-slate-200"
  };
  const dotColor = {
    success: "bg-emerald-500",
    warning: "bg-amber-500",
    error: "bg-red-500",
    info: "bg-sky-500"
  };

  const el = document.createElement("div");
  el.className = `nf-toast pointer-events-auto flex items-start gap-2.5 px-3.5 py-2.5 rounded border text-xs shadow-lg max-w-sm ${tones[tone] || tones.info}`;
  el.innerHTML = `
    <span class="w-2 h-2 rounded-full mt-1 shrink-0 ${dotColor[tone] || dotColor.info}"></span>
    <span class="flex-1 leading-relaxed">${escapeHtml(message)}</span>
    <button type="button" class="text-slate-400 hover:text-white leading-none ml-1" aria-label="Dismiss">&times;</button>
  `;
  el.querySelector("button").onclick = () => el.remove();
  stack.appendChild(el);

  if (durationMs > 0) {
    setTimeout(() => {
      if (el.parentNode) el.remove();
    }, durationMs);
  }
}

function toggleMobileSidebar(forceOpen = null) {
  const aside = document.getElementById("app-sidebar");
  const backdrop = document.getElementById("sidebar-backdrop");
  if (!aside || !backdrop) return;
  const open = forceOpen !== null ? forceOpen : aside.classList.contains("-translate-x-full");
  if (open) {
    aside.classList.remove("-translate-x-full");
    backdrop.classList.remove("hidden");
  } else {
    aside.classList.add("-translate-x-full");
    backdrop.classList.add("hidden");
  }
}

function toggleWorkspacePopover(forceOpen = null) {
  const pop = document.getElementById("workspace-popover");
  if (!pop) return;
  const open = forceOpen !== null ? forceOpen : pop.classList.contains("hidden");
  if (open) {
    pop.classList.remove("hidden");
    loadWorkspaces();
  } else {
    pop.classList.add("hidden");
  }
}

document.addEventListener("click", (e) => {
  const wrap = document.getElementById("workspace-menu-wrap");
  const pop = document.getElementById("workspace-popover");
  if (wrap && pop && !pop.classList.contains("hidden") && !wrap.contains(e.target)) {
    pop.classList.add("hidden");
  }
});

async function loadWorkspaces() {
  const listEl = document.getElementById("workspace-list");
  try {
    const res = await fetch("/api/workspaces", {
      headers: authToken ? { Authorization: `Bearer ${authToken}` } : {}
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const workspaces = await res.json();
    cachedWorkspaces = Array.isArray(workspaces) ? workspaces : [];

    if (!activeWorkspaceId && cachedWorkspaces.length > 0) {
      selectWorkspace(cachedWorkspaces[0].id, cachedWorkspaces[0].name, false);
    } else {
      renderWorkspaceList();
    }
  } catch (err) {
    if (listEl) {
      listEl.innerHTML = `<div class="text-[11px] text-slate-500 font-mono">No workspaces loaded (${escapeHtml(err.message)})</div>`;
    }
  }
}

function renderWorkspaceList() {
  const listEl = document.getElementById("workspace-list");
  if (!listEl) return;
  if (cachedWorkspaces.length === 0) {
    listEl.innerHTML = '<div class="text-[11px] text-slate-500 font-mono">No workspaces yet. Create one below.</div>';
    return;
  }
  listEl.innerHTML = "";
  cachedWorkspaces.forEach((ws) => {
    const active = ws.id === activeWorkspaceId;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `w-full text-left px-2 py-1.5 rounded flex items-center justify-between gap-2 transition-colors ${
      active
        ? "bg-[#1a2436] text-sky-300 border border-sky-700/60"
        : "hover:bg-[#161c28] text-slate-300 border border-transparent"
    }`;
    btn.innerHTML = `
      <div class="min-w-0">
        <div class="font-mono font-medium truncate">${escapeHtml(ws.name)}</div>
        ${ws.description ? `<div class="text-[10px] text-slate-400 truncate">${escapeHtml(ws.description)}</div>` : ""}
      </div>
      ${active ? '<span class="text-[10px] font-mono text-sky-400 shrink-0">Active</span>' : ""}
    `;
    btn.onclick = () => selectWorkspace(ws.id, ws.name, true);
    listEl.appendChild(btn);
  });
}

function selectWorkspace(id, name, closeAfter = false) {
  activeWorkspaceId = id;
  const label = document.getElementById("nav-workspace-label");
  if (label && name) label.innerText = name;
  renderWorkspaceList();
  if (closeAfter) {
    toggleWorkspacePopover(false);
    notify(`Switched workspace to "${name}".`, "info", 2500);
  }
}

async function createWorkspace() {
  const nameInput = document.getElementById("workspace-new-name");
  const descInput = document.getElementById("workspace-new-desc");
  const name = nameInput ? nameInput.value.trim() : "";
  const description = descInput ? descInput.value.trim() : "";
  if (!name) {
    notify("Enter a workspace name.", "warning");
    return;
  }

  try {
    const res = await fetch("/api/workspaces", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${authToken}`
      },
      body: JSON.stringify({ name, description: description || null })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);

    if (nameInput) nameInput.value = "";
    if (descInput) descInput.value = "";
    activeWorkspaceId = data.id ?? activeWorkspaceId;
    const label = document.getElementById("nav-workspace-label");
    if (label) label.innerText = data.name || name;
    await loadWorkspaces();
    notify(`Workspace "${data.name || name}" created.`, "success", 3000);
  } catch (err) {
    notify(`Workspace error: ${err.message}`, "error");
  }
}

async function initAuth() {
  try {
    const formData = new URLSearchParams();
    formData.append("username", "admin");
    formData.append("password", "cisco123");
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: formData
    });
    const data = await res.json();
    authToken = data.access_token;

    await Promise.all([
      loadWorkspaces(),
      loadDevices(),
      typeof loadCanvasTopology === "function" ? loadCanvasTopology() : Promise.resolve(),
      typeof loadGeminiStatus === "function" ? loadGeminiStatus() : Promise.resolve(),
      loadDrift(),
      loadCompliance(),
      loadPredictive(),
      loadAudit()
    ]);
  } catch (err) {
    console.error("Auth init error:", err);
    notify("Failed to connect to platform API.", "error");
  }
}

function switchTab(tabId) {
  document.querySelectorAll(".tab-content").forEach((el) => el.classList.add("hidden"));
  document.querySelectorAll(".nav-btn").forEach((el) => el.classList.remove("is-active"));

  const target = document.getElementById(`${tabId}-tab`);
  if (target) target.classList.remove("hidden");

  const btn = document.querySelector(`[data-tab="${tabId}"]`);
  if (btn) btn.classList.add("is-active");

  if (window.innerWidth < 1024) {
    toggleMobileSidebar(false);
  }

  if (tabId === "overview") {
    loadDevices();
    if (typeof loadCanvasTopology === "function") loadCanvasTopology();
  }
  if (tabId === "copilot" && typeof onEnterCopilotTab === "function") {
    onEnterCopilotTab();
  }
  if (tabId === "drift") loadDrift();
  if (tabId === "compliance") loadCompliance();
  if (tabId === "predictive") loadPredictive();
  if (tabId === "audit") loadAudit();
}

/* ----------------------------------------------------------------------------
 * Custom Device Modal
 * -------------------------------------------------------------------------- */
function selectDeviceType(type) {
  selectedType = type;
  document.querySelectorAll(".type-btn").forEach((b) => {
    b.className = "type-btn px-3 py-2 rounded border border-[#232b3a] bg-[#0d1118] text-slate-300 font-medium hover:border-[#374359]";
  });
  const activeBtn = document.getElementById(`type-btn-${type}`);
  if (activeBtn) {
    activeBtn.className = "type-btn px-3 py-2 rounded border border-sky-600 bg-sky-950/50 text-sky-200 font-semibold";
  }

  document.getElementById("opts-router").classList.add("hidden");
  document.getElementById("opts-switch").classList.add("hidden");
  document.getElementById("opts-pc").classList.add("hidden");

  const panel = document.getElementById(`opts-${type}`);
  if (panel) panel.classList.remove("hidden");

  if (type === "router") {
    document.getElementById("new-dev-name").value = "R" + (Math.floor(Math.random() * 80) + 3);
    document.getElementById("new-dev-ip").value = "192.168.100.1";
  } else if (type === "switch") {
    document.getElementById("new-dev-name").value = "SW" + (Math.floor(Math.random() * 80) + 10);
    document.getElementById("new-dev-ip").value = "192.168.100.30";
  } else if (type === "pc") {
    document.getElementById("new-dev-name").value = "PC" + (Math.floor(Math.random() * 80) + 1);
    document.getElementById("new-dev-ip").value = "192.168.100.101";
  }
}

function openAddDeviceModal() {
  selectDeviceType("switch");
  document.getElementById("addDeviceModal").classList.remove("hidden");
}

function closeAddDeviceModal() {
  document.getElementById("addDeviceModal").classList.add("hidden");
}

async function submitNewDevice() {
  const name = document.getElementById("new-dev-name").value.trim().toUpperCase();
  const ip = document.getElementById("new-dev-ip").value.trim();

  if (!name || !ip) {
    notify("Specify a valid hostname and IPv4 address.", "warning");
    return;
  }

  let options = {};
  if (selectedType === "router") {
    options = {
      routing_protocol: document.getElementById("router-routing").value,
      wan_ip: document.getElementById("router-wan-ip").value,
      dhcp_enabled: document.getElementById("router-dhcp-check").checked,
      dhcp_pool: `${name}_POOL`,
      dhcp_network: "192.168.10.0 255.255.255.0",
      dhcp_gateway: ip
    };
  } else if (selectedType === "switch") {
    const vlanInput = document.getElementById("switch-vlans").value;
    const vlansArr = vlanInput.split(",").map((v) => {
      const parts = v.trim().split(":");
      return { id: parts[0] || "10", name: parts[1] || "VLAN" };
    });
    options = {
      mgmt_vlan: document.getElementById("switch-mgmt-vlan").value,
      vlans: vlansArr,
      spanning_tree_portfast: document.getElementById("switch-portfast-check").checked
    };
  } else if (selectedType === "pc") {
    options = {
      gateway: document.getElementById("pc-gateway").value,
      subnet_mask: document.getElementById("pc-mask").value,
      is_dhcp: document.getElementById("pc-dhcp-check").checked
    };
  }

  const res = await fetch("/api/devices/custom", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${authToken}`
    },
    body: JSON.stringify({
      name,
      ip,
      device_type: selectedType,
      role: selectedType === "router" ? "Core/Edge Router" : selectedType === "pc" ? "End Device PC" : "Access Switch",
      options
    })
  });

  if (!res.ok) {
    const err = await res.json();
    notify(`Could not add device: ${err.detail}`, "error");
    return;
  }

  closeAddDeviceModal();
  await loadDevices();
  if (typeof loadCanvasTopology === "function") await loadCanvasTopology();
  loadAudit();
  notify(`Added ${name} (${selectedType.toUpperCase()})`, "success");
}

async function clearAllDevices() {
  if (!confirm("Clear all devices and links to start a blank Packet Tracer workspace?")) return;
  const res = await fetch("/api/devices/clear-all", {
    method: "DELETE",
    headers: { Authorization: `Bearer ${authToken}` }
  });
  const data = await res.json();
  if (typeof logSimulationConsole === "function") logSimulationConsole(data.message);
  notify("Workspace cleared.", "info");
  await loadDevices();
  if (typeof loadCanvasTopology === "function") await loadCanvasTopology();
  loadAudit();
}

async function loadSampleLab() {
  if (typeof canvasNodes !== "undefined" && canvasNodes.length > 0 && !confirm("Replace current workspace with the default 10-device enterprise lab?")) {
    return;
  }
  const res = await fetch("/api/topology/load-sample", {
    method: "POST",
    headers: { Authorization: `Bearer ${authToken}` }
  });
  const data = await res.json();
  if (typeof logSimulationConsole === "function") logSimulationConsole(data.message);
  notify("Enterprise sample topology restored.", "success");
  await loadDevices();
  if (typeof loadCanvasTopology === "function") await loadCanvasTopology();
  loadAudit();
}

async function deleteDevice(id, name, skipConfirm = false) {
  if (!skipConfirm && !confirm(`Delete device ${name} and all its cables?`)) return;
  await fetch(`/api/devices/${id}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${authToken}` }
  });
  await loadDevices();
  if (typeof loadCanvasTopology === "function") await loadCanvasTopology();
  loadAudit();
}

async function loadDevices() {
  try {
    const res = await fetch("/api/monitoring/live");
    const devices = await res.json();
    cachedDevices = devices;
    const tbody = document.getElementById("overview-devices-body");
    if (!tbody) return;
    tbody.innerHTML = "";

    let rCount = 0;
    let sCount = 0;
    let pCount = 0;
    let maxRisk = 0;
    let riskLevel = "LOW";

    const deploySelect = document.getElementById("deploy-target-device");
    if (deploySelect) deploySelect.innerHTML = "";

    if (devices.length === 0) {
      tbody.innerHTML = '<tr><td colspan="7" class="px-4 py-8 text-center text-slate-500">No devices placed. Drag hardware from the component dock or click "+ Add Device".</td></tr>';
      document.getElementById("stat-total-devices").innerText = "0";
      const tbEl = document.getElementById("stat-types-breakdown");
      if (tbEl) tbEl.innerText = "0 Routers / 0 Switches / 0 Hosts";
      document.getElementById("sidebar-total-nodes").innerText = "0";
      document.getElementById("sidebar-routers-count").innerText = "0";
      document.getElementById("sidebar-switches-count").innerText = "0";
      document.getElementById("sidebar-pcs-count").innerText = "0";
      document.getElementById("stat-risk-score").innerText = "Score 0/100";
      document.getElementById("stat-network-risk").innerText = "IDLE";
      updateChart([]);
      return;
    }

    devices.forEach((d) => {
      const roleLower = (d.role || "").toLowerCase();
      const isRouter = roleLower.includes("router");
      const isPC = roleLower.includes("pc") || roleLower.includes("end device") || roleLower.includes("laptop") || roleLower.includes("server");

      if (isRouter) rCount++;
      else if (isPC) pCount++;
      else sCount++;

      if (d.risk_score > maxRisk) {
        maxRisk = d.risk_score;
        riskLevel = d.risk_level;
      }

      if (deploySelect) {
        const opt = document.createElement("option");
        opt.value = d.device_id;
        opt.textContent = `${d.name} (${d.role} - ${d.ip})`;
        deploySelect.appendChild(opt);
      }

      const typeLabel = isRouter ? "ROUTER" : roleLower.includes("server") ? "SERVER" : roleLower.includes("laptop") ? "LAPTOP" : isPC ? "PC" : "SWITCH";
      const typeClass = isRouter
        ? "text-sky-300 border-sky-800/70 bg-sky-950/40"
        : isPC
          ? "text-amber-300 border-amber-800/70 bg-amber-950/40"
          : "text-slate-300 border-slate-700 bg-slate-800/50";

      const riskClass = d.risk_score >= 80
        ? "text-red-300 border-red-800/70 bg-red-950/40"
        : d.risk_score >= 60
          ? "text-amber-300 border-amber-800/70 bg-amber-950/40"
          : "text-emerald-300 border-emerald-800/70 bg-emerald-950/40";

      const tr = document.createElement("tr");
      tr.className = "hover:bg-[#161c28] transition-colors";
      tr.innerHTML = `
        <td class="px-1.5 sm:px-3 py-2"><span class="inline-block w-12 sm:w-14 text-center px-1 sm:px-1.5 py-0.5 rounded border text-[9px] sm:text-[10px] font-mono font-medium ${typeClass}">${typeLabel}</span></td>
        <td class="px-1.5 sm:px-3 py-2 font-semibold text-slate-100 font-mono text-[11px] sm:text-xs">${escapeHtml(d.name)}</td>
        <td class="px-1.5 sm:px-3 py-2 text-slate-400 hidden md:table-cell">${escapeHtml(d.role)}</td>
        <td class="px-1.5 sm:px-3 py-2 text-slate-200 font-mono tabular-nums text-[10px] sm:text-xs">${escapeHtml(d.ip)}</td>
        <td class="px-1.5 sm:px-3 py-2 hidden sm:table-cell"><span class="inline-flex items-center gap-1.5 text-[11px] font-mono text-emerald-400"><span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>${escapeHtml(d.status)}</span></td>
        <td class="px-1.5 sm:px-3 py-2 font-mono tabular-nums hidden sm:table-cell ${d.cpu_util > 70 ? "text-amber-300" : "text-slate-300"}">${d.cpu_util.toFixed(1)}% <span class="text-slate-600">/</span> <span class="px-1.5 py-0.5 rounded border text-[10px] ${riskClass}">${d.risk_score}</span></td>
        <td class="px-1.5 sm:px-3 py-2 text-right whitespace-nowrap space-x-0.5 sm:space-x-1">
          <button type="button" class="btn-cli px-1.5 sm:px-2 py-0.5 rounded bg-[#18202c] hover:bg-[#222d3d] text-slate-200 border border-[#2a3446] text-[10px] sm:text-[11px] font-mono">CLI</button>
          <button type="button" class="btn-cfg px-1.5 sm:px-2 py-0.5 rounded bg-[#18202c] hover:bg-[#222d3d] text-sky-300 border border-[#2a3446] text-[10px] sm:text-[11px] font-mono">Config</button>
          <button type="button" class="btn-del px-1 sm:px-2 py-0.5 rounded hover:bg-red-950/60 text-red-400 border border-transparent hover:border-red-900/60 text-[10px] sm:text-[11px]">Del</button>
        </td>
      `;
      tr.querySelector(".btn-cli").onclick = () => openPtDeviceModal(d.device_id, "cli");
      tr.querySelector(".btn-cfg").onclick = () => openPtDeviceModal(d.device_id, "fullcfg");
      tr.querySelector(".btn-del").onclick = () => deleteDevice(d.device_id, d.name);
      tbody.appendChild(tr);
    });

    document.getElementById("stat-total-devices").innerText = devices.length;
    document.getElementById("stat-types-breakdown").innerText = `${rCount} Routers / ${sCount} Switches / ${pCount} Hosts`;
    document.getElementById("sidebar-total-nodes").innerText = devices.length;
    document.getElementById("sidebar-routers-count").innerText = rCount;
    document.getElementById("sidebar-switches-count").innerText = sCount;
    document.getElementById("sidebar-pcs-count").innerText = pCount;

    document.getElementById("stat-risk-score").innerText = `Max score ${maxRisk}/100`;
    const netRiskEl = document.getElementById("stat-network-risk");
    netRiskEl.innerText = `${riskLevel}`;
    netRiskEl.className = `text-lg font-semibold font-mono tabular-nums ${maxRisk >= 80 ? "text-red-400" : maxRisk >= 60 ? "text-amber-400" : "text-emerald-400"}`;

    updateChart(devices);
    onTargetDeviceChanged();
  } catch (err) {
    console.error("Error loading devices:", err);
  }
}

function viewDeviceConfig(id) {
  if (typeof openPtDeviceModal === "function") openPtDeviceModal(id, "fullcfg");
}

function copyGeneratedConfig() {
  const copyText = document.getElementById("generated-config-box");
  if (!copyText || !copyText.value.trim()) {
    notify("Generate configuration commands first.", "warning");
    return;
  }
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(copyText.value);
  } else {
    copyText.select();
    document.execCommand("copy");
  }
  notify("CLI commands copied to clipboard.", "success");
}

/* ----------------------------------------------------------------------------
 * Categorized Configuration Catalog (No Emojis)
 * -------------------------------------------------------------------------- */
const CONFIG_CATALOG = {
  router: {
    badge: "Cisco Router",
    categories: [
      { id: "all", name: "All" },
      { id: "routing", name: "Routing Protocols" },
      { id: "services", name: "Services & NAT" },
      { id: "security", name: "Security" }
    ],
    templates: [
      {
        id: "router_ospf.j2",
        name: "OSPF Multi-Area Dynamic Routing",
        category: "routing",
        desc: "Configures Cisco OSPF routing process with router-id, networks, and areas.",
        fields: [
          { key: "ospf_process_id", label: "OSPF Process ID", default: "1", type: "number" },
          { key: "router_id", label: "Router-ID", default: "1.1.1.1", type: "text" },
          { key: "networks_raw", label: "Networks (net, wildcard, area; ...)", default: "192.168.10.0, 0.0.0.255, 0; 10.0.0.0, 0.0.0.3, 0", type: "text" }
        ]
      },
      {
        id: "router_eigrp.j2",
        name: "EIGRP Routing Protocol",
        category: "routing",
        desc: "Configures EIGRP autonomous system with network statements and no auto-summary.",
        fields: [
          { key: "eigrp_as", label: "Autonomous System (AS)", default: "100", type: "number" },
          { key: "networks_raw", label: "Networks (semicolon-separated)", default: "192.168.10.0; 10.0.0.0", type: "text" }
        ]
      },
      {
        id: "router_bgp.j2",
        name: "BGP Autonomous System Routing",
        category: "routing",
        desc: "Configures BGP neighbor peering and prefix advertisements.",
        fields: [
          { key: "local_as", label: "Local AS", default: "65001", type: "number" },
          { key: "neighbor_ip", label: "Neighbor IP", default: "10.0.0.2", type: "text" },
          { key: "remote_as", label: "Remote AS", default: "65002", type: "number" },
          { key: "adv_network", label: "Advertised Network", default: "192.168.10.0", type: "text" },
          { key: "adv_mask", label: "Subnet Mask", default: "255.255.255.0", type: "text" }
        ]
      },
      {
        id: "router_static_route.j2",
        name: "Static & Default Gateway Routes",
        category: "routing",
        desc: "Configures static prefix routes and default gateway.",
        fields: [
          { key: "default_gateway", label: "Default Next-Hop IP", default: "10.0.0.2", type: "text" },
          { key: "static_prefix", label: "Static Prefix", default: "172.16.0.0", type: "text" },
          { key: "static_mask", label: "Subnet Mask", default: "255.255.0.0", type: "text" },
          { key: "static_next_hop", label: "Next-Hop IP", default: "10.0.0.2", type: "text" }
        ]
      },
      {
        id: "router_dhcp_server.j2",
        name: "DHCP Server Pool",
        category: "services",
        desc: "Allocates dynamic LAN addresses with excluded range and DNS.",
        fields: [
          { key: "pool_name", label: "Pool Name", default: "CORP_LAN", type: "text" },
          { key: "network", label: "Network", default: "192.168.10.0", type: "text" },
          { key: "netmask", label: "Subnet Mask", default: "255.255.255.0", type: "text" },
          { key: "default_router", label: "Default Router", default: "192.168.10.1", type: "text" },
          { key: "dns_server", label: "DNS Server", default: "8.8.8.8", type: "text" },
          { key: "excluded_raw", label: "Excluded Range", default: "192.168.10.1 192.168.10.10", type: "text" }
        ]
      },
      {
        id: "router_nat_pat.j2",
        name: "NAT / PAT Overload",
        category: "services",
        desc: "Maps inside private LAN traffic onto the WAN outside interface.",
        fields: [
          { key: "inside_interface", label: "Inside Interface", default: "GigabitEthernet0/0", type: "text" },
          { key: "outside_interface", label: "Outside Interface", default: "GigabitEthernet0/1", type: "text" },
          { key: "lan_network", label: "Inside Network", default: "192.168.10.0", type: "text" },
          { key: "wildcard", label: "Wildcard Mask", default: "0.0.0.255", type: "text" }
        ]
      },
      {
        id: "router_intervlan_subinterfaces.j2",
        name: "Router-on-a-Stick (802.1Q Sub-interfaces)",
        category: "services",
        desc: "Configures dot1Q sub-interfaces for Inter-VLAN routing.",
        fields: [
          { key: "main_interface", label: "Physical Interface", default: "GigabitEthernet0/0", type: "text" },
          { key: "sub_vlans_raw", label: "Sub-interfaces (vlan:ip:mask; ...)", default: "10:192.168.10.1:255.255.255.0; 20:192.168.20.1:255.255.255.0", type: "text" }
        ]
      },
      {
        id: "router_acl_security.j2",
        name: "Access Control List (ACL)",
        category: "security",
        desc: "Applies standard or extended ACL traffic filtering on an interface.",
        fields: [
          { key: "acl_type", label: "ACL Type", default: "extended", type: "select", options: ["extended", "standard"] },
          { key: "acl_name", label: "ACL Name / Number", default: "FILTER_MALICIOUS", type: "text" },
          { key: "target_interface", label: "Interface", default: "GigabitEthernet0/1", type: "text" },
          { key: "direction", label: "Direction", default: "in", type: "select", options: ["in", "out"] }
        ]
      },
      {
        id: "common_ssh_hardening.j2",
        name: "SSH v2 & VTY Line Hardening",
        category: "security",
        desc: "Enforces SSH v2, 2048-bit RSA modulus, and local AAA.",
        fields: [
          { key: "domain_name", label: "Domain Name", default: "lab.internal", type: "text" },
          { key: "admin_user", label: "Admin Username", default: "admin", type: "text" },
          { key: "admin_password", label: "Admin Secret", default: "cisco123", type: "text" }
        ]
      }
    ]
  },
  switch: {
    badge: "Cisco Switch",
    categories: [
      { id: "all", name: "All" },
      { id: "vlans", name: "VLANs & Trunks" },
      { id: "l3", name: "Layer 3 & SVI" },
      { id: "security", name: "STP & Port Security" },
      { id: "aggregation", name: "EtherChannel" }
    ],
    templates: [
      {
        id: "switch_vlans_trunks.j2",
        name: "VLAN Database & 802.1Q Trunks",
        category: "vlans",
        desc: "Creates named VLANs and configures trunk port allowed-vlan lists.",
        fields: [
          { key: "vlans_raw", label: "VLANs (id:name, ...)", default: "10:HR, 20:IT, 30:SALES, 100:MGMT", type: "text" },
          { key: "trunk_interfaces_raw", label: "Trunk Interface(s)", default: "GigabitEthernet0/1", type: "text" },
          { key: "allowed_vlans", label: "Allowed VLANs", default: "10,20,30,100", type: "text" }
        ]
      },
      {
        id: "switch_svi_l3.j2",
        name: "Layer 3 SVI & Inter-VLAN Routing",
        category: "l3",
        desc: "Enables ip routing and configures SVI gateway interfaces.",
        fields: [
          { key: "svis_raw", label: "SVIs (vlan:ip:mask; ...)", default: "10:192.168.10.1:255.255.255.0; 20:192.168.20.1:255.255.255.0", type: "text" }
        ]
      },
      {
        id: "switch_spanning_tree.j2",
        name: "Rapid-PVST & BPDU Guard",
        category: "security",
        desc: "Configures Rapid-PVST root bridge priorities and BPDU Guard defaults.",
        fields: [
          { key: "stp_mode", label: "STP Mode", default: "rapid-pvst", type: "text" },
          { key: "root_primary_vlans", label: "Root Primary VLANs", default: "10,20", type: "text" },
          { key: "root_secondary_vlans", label: "Root Secondary VLANs", default: "30,100", type: "text" }
        ]
      },
      {
        id: "switch_port_security.j2",
        name: "Port Security (Sticky MAC)",
        category: "security",
        desc: "Caps MAC count per access interface with violation enforcement.",
        fields: [
          { key: "access_interfaces_raw", label: "Access Interfaces", default: "FastEthernet0/1, FastEthernet0/2", type: "text" },
          { key: "max_mac", label: "Max MAC Count", default: 2, type: "number" },
          { key: "violation_mode", label: "Violation Mode", default: "restrict", type: "select", options: ["restrict", "shutdown", "protect"] }
        ]
      },
      {
        id: "switch_dhcp_snooping.j2",
        name: "DHCP Snooping & DAI",
        category: "security",
        desc: "Enables DHCP snooping per VLAN with trusted uplink interfaces.",
        fields: [
          { key: "snooping_vlans", label: "Protected VLANs", default: "10,20,30,100", type: "text" },
          { key: "trusted_interfaces_raw", label: "Trusted Uplinks", default: "GigabitEthernet0/1", type: "text" }
        ]
      },
      {
        id: "switch_etherchannel_lacp.j2",
        name: "LACP Port-Channel Aggregation",
        category: "aggregation",
        desc: "Bundles physical links into an 802.3ad LACP Port-Channel.",
        fields: [
          { key: "channel_group", label: "Group ID", default: 1, type: "number" },
          { key: "lacp_mode", label: "LACP Mode", default: "active", type: "select", options: ["active", "passive"] },
          { key: "member_interfaces_raw", label: "Member Ports", default: "GigabitEthernet0/1, GigabitEthernet0/2", type: "text" }
        ]
      },
      {
        id: "common_ssh_hardening.j2",
        name: "SSH v2 & VTY Hardening",
        category: "security",
        desc: "Enforces SSH v2 and 2048-bit RSA keys.",
        fields: [
          { key: "domain_name", label: "Domain Name", default: "lab.internal", type: "text" },
          { key: "admin_user", label: "Admin Username", default: "admin", type: "text" },
          { key: "admin_password", label: "Admin Secret", default: "cisco123", type: "text" }
        ]
      }
    ]
  },
  pc: {
    badge: "End Host / PC",
    categories: [
      { id: "all", name: "All" },
      { id: "addressing", name: "IP & DHCP" }
    ],
    templates: [
      {
        id: "pc_network_setup.j2",
        name: "Host Static IP / DHCP Profile",
        category: "addressing",
        desc: "Generates Packet Tracer & GNS3 VPCS IP addressing commands.",
        fields: [
          { key: "is_dhcp", label: "DHCP Client Mode", default: false, type: "checkbox" },
          { key: "ip_address", label: "IPv4 Address", default: "192.168.10.50", type: "text" },
          { key: "subnet_mask", label: "Subnet Mask", default: "255.255.255.0", type: "text" },
          { key: "default_gateway", label: "Default Gateway", default: "192.168.10.1", type: "text" },
          { key: "test_target", label: "Test Ping Target", default: "8.8.8.8", type: "text" }
        ]
      }
    ]
  }
};

function onTargetDeviceChanged() {
  const select = document.getElementById("deploy-target-device");
  if (!select) return;
  const devId = select.value;
  const dev = cachedDevices.find((d) => d.device_id == devId || d.id == devId);

  if (dev) {
    const roleLower = (dev.role || "").toLowerCase();
    if (roleLower.includes("router") || dev.device_type === "router") {
      currentConfigType = "router";
    } else if (roleLower.includes("pc") || roleLower.includes("end device") || roleLower.includes("laptop") || roleLower.includes("server")) {
      currentConfigType = "pc";
    } else {
      currentConfigType = "switch";
    }
  } else {
    currentConfigType = "switch";
  }

  const catalogData = CONFIG_CATALOG[currentConfigType] || CONFIG_CATALOG.switch;
  const badge = document.getElementById("config-target-type-badge");
  if (badge) badge.innerText = catalogData.badge;

  activeCategoryId = "all";
  renderConfigCategories();
  renderTemplatePresets();
}

function renderConfigCategories() {
  const pillsContainer = document.getElementById("config-category-pills");
  if (!pillsContainer) return;
  const catalogData = CONFIG_CATALOG[currentConfigType] || CONFIG_CATALOG.switch;
  pillsContainer.innerHTML = "";

  catalogData.categories.forEach((cat) => {
    const isActive = cat.id === activeCategoryId;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = isActive
      ? "px-2.5 py-1 rounded text-[11px] font-semibold bg-[#0284c7] text-white"
      : "px-2.5 py-1 rounded text-[11px] font-medium bg-[#141923] border border-[#232b3a] text-slate-300 hover:text-white hover:border-[#313d52]";
    btn.innerText = cat.name;
    btn.onclick = () => {
      activeCategoryId = cat.id;
      renderConfigCategories();
      renderTemplatePresets();
    };
    pillsContainer.appendChild(btn);
  });
}

function renderTemplatePresets() {
  const select = document.getElementById("deploy-template-name");
  if (!select) return;
  const catalogData = CONFIG_CATALOG[currentConfigType] || CONFIG_CATALOG.switch;
  const filtered = activeCategoryId === "all"
    ? catalogData.templates
    : catalogData.templates.filter((t) => t.category === activeCategoryId);

  select.innerHTML = "";
  filtered.forEach((t) => {
    const opt = document.createElement("option");
    opt.value = t.id;
    opt.innerText = t.name;
    select.appendChild(opt);
  });

  onTemplatePresetChanged();
}

function onTemplatePresetChanged() {
  const select = document.getElementById("deploy-template-name");
  if (!select) return;
  const templateId = select.value;
  const catalogData = CONFIG_CATALOG[currentConfigType] || CONFIG_CATALOG.switch;
  const tmpl = catalogData.templates.find((t) => t.id === templateId);

  const descEl = document.getElementById("template-description-text");
  const container = document.getElementById("dynamic-params-container");
  if (!container) return;

  if (!tmpl) {
    if (descEl) descEl.innerText = "";
    container.innerHTML = "";
    return;
  }

  if (descEl) descEl.innerText = tmpl.desc;
  container.innerHTML = "";

  tmpl.fields.forEach((f) => {
    const div = document.createElement("div");
    div.className = "space-y-1";

    const label = document.createElement("label");
    label.className = "block text-[11px] text-slate-400 font-medium";
    label.innerText = f.label;
    div.appendChild(label);

    if (f.type === "select") {
      const sel = document.createElement("select");
      sel.id = `param_${f.key}`;
      sel.className = "w-full nf-input rounded p-1.5 text-xs";
      f.options.forEach((o) => {
        const opt = document.createElement("option");
        opt.value = o;
        opt.innerText = o.toUpperCase();
        if (o === f.default) opt.selected = true;
        sel.appendChild(opt);
      });
      div.appendChild(sel);
    } else if (f.type === "checkbox") {
      const wrap = document.createElement("label");
      wrap.className = "flex items-center gap-2 pt-1 cursor-pointer";
      const chk = document.createElement("input");
      chk.type = "checkbox";
      chk.id = `param_${f.key}`;
      chk.checked = f.default;
      chk.className = "rounded bg-[#0d1118] border-[#232b3a] text-sky-500";
      const sp = document.createElement("span");
      sp.className = "text-xs text-slate-300";
      sp.innerText = "Enabled";
      wrap.appendChild(chk);
      wrap.appendChild(sp);
      div.appendChild(wrap);
    } else {
      const inp = document.createElement("input");
      inp.type = f.type || "text";
      inp.id = `param_${f.key}`;
      inp.value = f.default;
      inp.className = "w-full nf-input rounded p-1.5 text-xs font-mono";
      div.appendChild(inp);
    }

    container.appendChild(div);
  });
}

async function generateConfig() {
  const templateId = document.getElementById("deploy-template-name").value;
  const catalogData = CONFIG_CATALOG[currentConfigType] || CONFIG_CATALOG.switch;
  const tmpl = catalogData.templates.find((t) => t.id === templateId);
  if (!tmpl) return;

  const variables = {};
  tmpl.fields.forEach((f) => {
    const el = document.getElementById(`param_${f.key}`);
    if (el) variables[f.key] = f.type === "checkbox" ? el.checked : el.value;
  });

  if (variables.networks_raw) {
    if (templateId === "router_ospf.j2") {
      variables.networks = variables.networks_raw.split(";").map((entry) => {
        const parts = entry.trim().split(",").map((p) => p.trim());
        return { network: parts[0] || "10.0.0.0", wildcard: parts[1] || "0.0.0.255", area: parts[2] || "0" };
      });
    } else {
      variables.networks = variables.networks_raw.split(";").map((n) => ({ network: n.trim() }));
    }
  }
  if (variables.sub_vlans_raw) {
    variables.subinterfaces = variables.sub_vlans_raw.split(";").map((entry) => {
      const parts = entry.trim().split(":").map((p) => p.trim());
      return { vlan_id: parts[0] || "10", ip: parts[1] || "192.168.10.1", mask: parts[2] || "255.255.255.0" };
    });
  }
  if (variables.vlans_raw) {
    variables.vlans = variables.vlans_raw.split(",").map((entry) => {
      const parts = entry.trim().split(":").map((p) => p.trim());
      return { id: parts[0] || "10", name: parts[1] || "VLAN" };
    });
  }
  if (variables.svis_raw) {
    variables.svis = variables.svis_raw.split(";").map((entry) => {
      const parts = entry.trim().split(":").map((p) => p.trim());
      return { vlan_id: parts[0] || "10", ip: parts[1] || "192.168.10.1", mask: parts[2] || "255.255.255.0" };
    });
  }
  if (variables.trunk_interfaces_raw) variables.trunk_interfaces = variables.trunk_interfaces_raw.split(",").map((i) => i.trim());
  if (variables.access_interfaces_raw) variables.access_interfaces = variables.access_interfaces_raw.split(",").map((i) => i.trim());
  if (variables.member_interfaces_raw) variables.member_interfaces = variables.member_interfaces_raw.split(",").map((i) => i.trim());
  if (variables.trusted_interfaces_raw) variables.trusted_interfaces = variables.trusted_interfaces_raw.split(",").map((i) => i.trim());
  if (variables.excluded_raw) variables.excluded_addresses = [variables.excluded_raw.trim()];
  if (variables.adv_network && variables.adv_mask) variables.networks = [{ network: variables.adv_network, netmask: variables.adv_mask }];
  if (variables.neighbor_ip && variables.remote_as) variables.neighbors = [{ ip: variables.neighbor_ip, remote_as: variables.remote_as }];

  const res = await fetch("/api/configurations/generate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ template_name: templateId, variables })
  });
  if (!res.ok) {
    const err = await res.json();
    notify(`Generation failed: ${err.detail}`, "error");
    return;
  }
  const data = await res.json();
  document.getElementById("generated-config-box").value = data.generated_config;
  notify(`Rendered ${templateId}.`, "success", 2500);
}

async function validateConfig() {
  const box = document.getElementById("generated-config-box");
  const resultEl = document.getElementById("config-validate-result");
  const commands = box ? box.value : "";
  if (!commands.trim()) {
    notify("Generate or enter CLI commands first.", "warning");
    return;
  }

  try {
    const res = await fetch("/api/configs/validate", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${authToken}`
      },
      body: JSON.stringify({ config_text: commands })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);

    const valid = Boolean(data.valid);
    const errors = Array.isArray(data.errors) ? data.errors : [];
    const warnings = Array.isArray(data.warnings) ? data.warnings : [];
    const checked = data.interfaces_checked ?? 0;

    if (resultEl) {
      resultEl.className = valid
        ? "rounded border p-2.5 text-xs font-mono space-y-1 border-emerald-700/70 bg-emerald-950/30 text-emerald-200"
        : "rounded border p-2.5 text-xs font-mono space-y-1 border-red-700/70 bg-red-950/30 text-red-200";
      const lines = [
        `<div class="font-semibold">${valid ? "Validation Passed" : "Validation Failed"} (${checked} interface(s) checked)</div>`
      ];
      errors.forEach((err) => lines.push(`<div class="text-red-300">- Error: ${escapeHtml(err)}</div>`));
      warnings.forEach((warn) => lines.push(`<div class="text-amber-300">- Warning: ${escapeHtml(warn)}</div>`));
      resultEl.innerHTML = lines.join("");
      resultEl.classList.remove("hidden");
    }

    notify(
      valid ? `Config valid (${checked} interface(s) checked).` : `Config validation failed (${errors.length} error(s)).`,
      valid ? "success" : "error"
    );
  } catch (err) {
    notify(`Validation error: ${err.message}`, "error");
  }
}

async function rollbackConfig() {
  const devId = document.getElementById("deploy-target-device").value;
  if (!devId) { notify("Select a target device first.", "warning"); return; }
  if (!confirm("Roll back target device configuration to the previous backup?")) return;

  try {
    const res = await fetch(`/api/configs/${encodeURIComponent(devId)}/rollback`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${authToken}`
      },
      body: JSON.stringify({})
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);

    const restored = data.restored_config || data.config || data.running_config;
    if (restored) {
      const box = document.getElementById("generated-config-box");
      if (box) box.value = restored;
    }
    notify(data.message || `Rolled back device #${devId} configuration.`, "success", 5000);
    loadDevices();
    loadDrift();
    loadAudit();
  } catch (err) {
    notify(`Rollback failed: ${err.message}`, "error");
  }
}

async function deployConfig() {
  const confirmed = document.getElementById("deploy-confirm-check").checked;
  const devId = document.getElementById("deploy-target-device").value;
  const commands = document.getElementById("generated-config-box").value;

  if (!devId) { notify("Select a target device first.", "warning"); return; }
  if (!commands.trim()) { notify("Generate or enter CLI commands first.", "warning"); return; }
  if (!confirmed) { notify("Enable deployment confirmation checkbox before executing.", "warning"); return; }

  const res = await fetch("/api/configurations/deploy", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${authToken}`
    },
    body: JSON.stringify({ device_id: parseInt(devId, 10), config_commands: commands, confirm: true })
  });
  const data = await res.json();
  notify(`Deployment ${data.status} (pre: ${data.pre_backup_commit}, post: ${data.post_backup_commit})`, "success", 5500);
  loadDevices();
  loadAudit();
}

/* ----------------------------------------------------------------------------
 * Drift Detection, Diff Viewer, Compliance, Predictive Engine, Audit
 * -------------------------------------------------------------------------- */
async function loadDrift() {
  const res = await fetch("/api/drift");
  const list = await res.json();
  cachedDriftEvents = list;
  const statDrift = document.getElementById("stat-drift-events");
  if (statDrift) statDrift.innerText = list.length;

  const tbody = document.getElementById("drift-table-body");
  if (!tbody) return;
  if (list.length === 0) {
    tbody.innerHTML = '<tr><td colspan="7" class="px-4 py-6 text-center text-slate-500">No configuration drift detected. Running configs match approved Golden Baselines.</td></tr>';
    return;
  }
  tbody.innerHTML = "";
  list.forEach((e) => {
    const tr = document.createElement("tr");
    tr.className = "hover:bg-[#161c28]";
    tr.innerHTML = `
      <td class="px-3 py-2 font-semibold text-white">${escapeHtml(e.device_name)}</td>
      <td class="px-3 py-2"><span class="px-1.5 py-0.5 rounded border text-[10px] border-red-800/70 bg-red-950/40 text-red-300 font-semibold">${escapeHtml(e.severity)}</span></td>
      <td class="px-3 py-2 text-emerald-400 tabular-nums">+${e.added_lines}</td>
      <td class="px-3 py-2 text-red-400 tabular-nums">-${e.removed_lines}</td>
      <td class="px-3 py-2 text-slate-400 tabular-nums">${new Date(e.detected_at).toLocaleTimeString()}</td>
      <td class="px-3 py-2 text-amber-300">${escapeHtml(e.status)}</td>
      <td class="px-3 py-2"><button type="button" class="btn-diff text-sky-400 hover:text-sky-300 underline text-xs">Inspect Diff</button></td>
    `;
    tr.querySelector(".btn-diff").onclick = () => openDiffModal(e);
    tbody.appendChild(tr);
  });
}

function openDiffModal(ev) {
  const title = document.getElementById("diff-modal-title");
  const container = document.getElementById("diff-modal-lines");
  if (!title || !container) return;
  title.innerText = `Configuration Diff — ${ev.device_name}`;
  container.innerHTML = "";

  const lines = (ev.diff_text || "No line differences recorded.").split("\n");
  lines.forEach((line) => {
    const div = document.createElement("div");
    div.className = "px-2 py-0.5 whitespace-pre-wrap";
    if (line.startsWith("+") && !line.startsWith("+++")) {
      div.className += " bg-emerald-950/40 text-emerald-300";
    } else if (line.startsWith("-") && !line.startsWith("---")) {
      div.className += " bg-red-950/40 text-red-300";
    } else {
      div.className += " text-slate-400";
    }
    div.textContent = line;
    container.appendChild(div);
  });
  document.getElementById("diffModal").classList.remove("hidden");
}

function closeDiffModal() {
  document.getElementById("diffModal").classList.add("hidden");
}

async function runDriftScan() {
  const res = await fetch("/api/drift/scan", {
    method: "POST",
    headers: { Authorization: `Bearer ${authToken}` }
  });
  const data = await res.json();
  notify(`Drift scan completed (${data.total_devices_scanned} devices scanned).`, "info");
  loadDrift();
}

async function loadCompliance() {
  const res = await fetch("/api/compliance");
  const list = await res.json();

  if (list.length > 0) {
    const passed = list.filter((i) => i.status === "PASS").length;
    const pct = Math.round((passed / list.length) * 100);
    const sc = document.getElementById("stat-compliance-score");
    if (sc) sc.innerText = `${pct}%`;
  }

  const tbody = document.getElementById("compliance-table-body");
  if (!tbody) return;
  if (list.length === 0) {
    tbody.innerHTML = '<tr><td colspan="5" class="px-4 py-6 text-center text-slate-500">No compliance audit data yet. Run an audit scan above.</td></tr>';
    return;
  }
  tbody.innerHTML = "";
  list.forEach((c) => {
    const badge = c.status === "PASS"
      ? "text-emerald-300 border-emerald-800/70 bg-emerald-950/40"
      : c.status === "WARNING"
        ? "text-amber-300 border-amber-800/70 bg-amber-950/40"
        : "text-red-300 border-red-800/70 bg-red-950/40";
    tbody.innerHTML += `
      <tr class="hover:bg-[#161c28]">
        <td class="px-3 py-2 font-semibold text-white">${escapeHtml(c.device_name)}</td>
        <td class="px-3 py-2 text-slate-300">${escapeHtml(c.category)}</td>
        <td class="px-3 py-2 text-slate-400">${escapeHtml(c.rule_name)}</td>
        <td class="px-3 py-2"><span class="px-1.5 py-0.5 rounded border text-[10px] font-semibold ${badge}">${escapeHtml(c.status)}</span></td>
        <td class="px-3 py-2 text-slate-400 font-sans">${escapeHtml(c.details || "-")}</td>
      </tr>
    `;
  });
}

async function runComplianceScan() {
  await fetch("/api/compliance/scan", {
    method: "POST",
    headers: { Authorization: `Bearer ${authToken}` }
  });
  notify("Compliance policy evaluation completed.", "success");
  loadCompliance();
}

async function loadPredictive() {
  try {
    const res = await fetch("/api/predictions/overview");
    const preds = await res.json();
    if (!preds || preds.length === 0) {
      document.getElementById("pred-risk-title").innerText = "IDLE — No devices on canvas";
      document.getElementById("pred-risk-desc").innerText = "Place devices on Topology Studio to inspect telemetry health.";
      document.getElementById("pred-recommendation-box").innerText = "No active nodes to evaluate.";
      return;
    }

    const latest = preds[0];
    const titleEl = document.getElementById("pred-risk-title");
    const descEl = document.getElementById("pred-risk-desc");
    const recBox = document.getElementById("pred-recommendation-box");
    const confEl = document.getElementById("pred-confidence-label");

    titleEl.innerText = `${latest.risk_level} RISK (${latest.risk_score}/100) — ${latest.device_name}`;
    titleEl.className = `text-base font-semibold font-mono tabular-nums mt-1 ${
      latest.risk_score >= 80 ? "text-red-400" : latest.risk_score >= 60 ? "text-amber-400" : "text-emerald-400"
    }`;

    descEl.innerText = latest.reasons && latest.reasons.length ? latest.reasons.join(" — ") : "All telemetry metrics are within nominal ranges.";
    recBox.innerText = latest.recommendation;
    if (confEl) confEl.innerText = latest.confidence || "RULE_STATISTICAL_CONFIRMED";

    const factors = [
      { label: "CPU Trend & Utilization Spikes", val: latest.factors.cpu_trend || 0, max: 35 },
      { label: "Memory Allocation Trend", val: latest.factors.memory_trend || 0, max: 25 },
      { label: "Interface Error Rate (CRC/Input)", val: latest.factors.interface_errors || 0, max: 30 },
      { label: "Packet Drops & Anomalies", val: (latest.factors.packet_drops || 0) + (latest.factors.anomalies_drift || 0), max: 30 }
    ];

    const factorsList = document.getElementById("pred-factors-list");
    factorsList.innerHTML = factors.map((f) => {
      const pct = Math.min(100, Math.round((f.val / f.max) * 100));
      const barColor = f.val >= 20 ? "bg-red-500" : f.val > 0 ? "bg-amber-500" : "bg-emerald-500";
      const textColor = f.val > 0 ? "text-amber-300 font-semibold" : "text-emerald-400";
      return `
        <div class="p-2.5 bg-[#0d1118] rounded border border-[#232b3a] space-y-1.5">
          <div class="flex items-center justify-between text-xs">
            <span class="text-slate-300 font-sans">${f.label}</span>
            <span class="font-mono tabular-nums ${textColor}">+${f.val} pts</span>
          </div>
          <div class="w-full h-1.5 bg-[#1a2230] rounded overflow-hidden">
            <div class="h-full ${barColor}" style="width: ${Math.max(4, pct)}%"></div>
          </div>
        </div>
      `;
    }).join("");
  } catch (err) {
    console.error("Error loading predictive data:", err);
  }
}

async function triggerDemoIncident() {
  const res = await fetch("/api/demo/trigger-incident", {
    method: "POST",
    headers: { Authorization: `Bearer ${authToken}` }
  });
  const data = await res.json();
  notify(`Incident simulated on ${data.device}: Risk ${data.risk_score}/100 (${data.risk_level})`, "warning", 5500);
  loadDevices();
  loadPredictive();
  loadAudit();
  switchTab("predictive");
}

async function loadAudit() {
  const res = await fetch("/api/audit-logs");
  const list = await res.json();
  const tbody = document.getElementById("audit-table-body");
  if (!tbody) return;
  tbody.innerHTML = "";
  list.forEach((a) => {
    const resClass = a.result === "SUCCESS" ? "text-emerald-400" : "text-amber-400";
    tbody.innerHTML += `
      <tr class="hover:bg-[#161c28]">
        <td class="px-3 py-2 font-medium text-white">${escapeHtml(a.user_name)}</td>
        <td class="px-3 py-2 text-sky-300 font-mono">${escapeHtml(a.action)}</td>
        <td class="px-3 py-2 text-slate-300 font-mono">${escapeHtml(a.target)}</td>
        <td class="px-3 py-2 font-mono text-[11px] ${resClass}">${escapeHtml(a.result)}</td>
        <td class="px-3 py-2 text-slate-400 tabular-nums">${new Date(a.timestamp).toLocaleTimeString()}</td>
        <td class="px-3 py-2 text-slate-400 font-sans">${escapeHtml(a.details || "-")}</td>
      </tr>
    `;
  });
}

function updateChart(devices) {
  const onlineEl = document.getElementById("telemetry-online-summary");
  const avgCpuEl = document.getElementById("telemetry-avg-cpu");
  const peakEl = document.getElementById("telemetry-peak-node");

  if (!devices || devices.length === 0) {
    if (onlineEl) onlineEl.innerText = "0 / 0";
    if (avgCpuEl) avgCpuEl.innerText = "0.0%";
    if (peakEl) peakEl.innerText = "Idle";
  } else {
    const onlineCnt = devices.filter((d) => (d.status || "").toLowerCase() === "online").length;
    const avgCpu = devices.reduce((acc, d) => acc + (d.cpu_util || 0), 0) / devices.length;
    const peak = devices.reduce((best, d) => ((d.cpu_util || 0) > (best.cpu_util || 0) ? d : best), devices[0]);
    if (onlineEl) onlineEl.innerText = `${onlineCnt} / ${devices.length}`;
    if (avgCpuEl) avgCpuEl.innerText = `${avgCpu.toFixed(1)}%`;
    if (peakEl) peakEl.innerText = `${peak.name} ${peak.cpu_util.toFixed(0)}%`;
  }

  const ctx = document.getElementById("overviewTelemetryChart");
  if (!ctx || typeof Chart === "undefined") return;

  const labels = ["-25m", "-20m", "-15m", "-10m", "-5m", "Now"];
  const focus = devices.find((d) => (d.cpu_util || 0) >= 40) || devices.find((d) => d.name === "SW4") || devices[0];
  const currentCpu = focus ? Number(focus.cpu_util || 0) : 0;
  const currentErrors = focus ? Number(focus.interface_errors || 0) : 0;

  let cpuData;
  let errorData;
  if (!focus || currentCpu === 0) {
    cpuData = [0, 0, 0, 0, 0, 0];
    errorData = [0, 0, 0, 0, 0, 0];
  } else if (currentCpu >= 40) {
    cpuData = [12, 19, 31, 46, 64, currentCpu];
    errorData = [0, 2, 6, 15, 31, currentErrors];
  } else {
    cpuData = [0.82, 0.90, 0.86, 0.94, 0.91, 1.0].map((m) => Number((currentCpu * m).toFixed(1)));
    errorData = [0, 0, 0, 0, 0, currentErrors];
  }

  if (telemetryChart) {
    telemetryChart.data.datasets[0].label = `${focus ? focus.name : "Lab"} CPU (%)`;
    telemetryChart.data.datasets[1].label = `${focus ? focus.name : "Lab"} IF Errors`;
    telemetryChart.data.datasets[0].data = cpuData;
    telemetryChart.data.datasets[1].data = errorData;
    telemetryChart.update();
    return;
  }

  telemetryChart = new Chart(ctx, {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: `${focus ? focus.name : "Lab"} CPU (%)`,
          data: cpuData,
          borderColor: "#0ea5e9",
          backgroundColor: "rgba(14, 165, 233, 0.08)",
          borderWidth: 2,
          pointRadius: 2.5,
          tension: 0.25,
          fill: true
        },
        {
          label: `${focus ? focus.name : "Lab"} IF Errors`,
          data: errorData,
          borderColor: "#ef4444",
          backgroundColor: "rgba(239, 68, 68, 0.06)",
          borderWidth: 2,
          pointRadius: 2.5,
          tension: 0.25,
          fill: true
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: "#94a3b8", boxWidth: 10, font: { family: "'IBM Plex Mono'", size: 10 } } }
      },
      scales: {
        x: { grid: { color: "#1c2330" }, ticks: { color: "#64748b", font: { family: "'IBM Plex Mono'", size: 10 } } },
        y: { grid: { color: "#1c2330" }, ticks: { color: "#64748b", font: { family: "'IBM Plex Mono'", size: 10 } } }
      }
    }
  });
}

/* ============================================================================
 * NetForge Studio — Live GNS3 Server Integration Module
 * ============================================================================ */

async function loadGns3Status() {
  try {
    const res = await fetch("/api/gns3/status");
    const st = await res.json();

    const dot = document.getElementById("nav-gns3-dot");
    const mobileDot = document.getElementById("mobile-gns3-dot");
    const label = document.getElementById("nav-gns3-label");
    const badge = document.getElementById("gns3-modal-status-badge");
    const detail = document.getElementById("gns3-status-detail");
    const urlInput = document.getElementById("gns3-server-url-input");

    if (urlInput && st.server_url && !urlInput.value.trim()) {
      urlInput.value = st.server_url;
    }

    if (st.connected) {
      if (dot) dot.className = "w-2 h-2 rounded-full bg-emerald-500";
      if (mobileDot) mobileDot.className = "w-1.5 h-1.5 rounded-full bg-emerald-500";
      if (label) label.innerText = st.version ? `GNS3 v${st.version}` : "GNS3 Live";
      if (badge) {
        badge.className = "text-[10px] px-2 py-0.5 rounded bg-emerald-950/60 text-emerald-300 border border-emerald-800/80 font-mono";
        badge.innerText = `Connected (${st.version || "v2"})`;
      }
      if (detail) {
        const tCnt = typeof st.templates_count === "number" ? st.templates_count : 0;
        const pCnt = typeof st.projects_count === "number" ? st.projects_count : 0;
        detail.className = "text-[11px] font-mono text-emerald-400";
        detail.innerText = `${tCnt} templates · ${pCnt} projects`;
      }
    } else {
      if (dot) dot.className = "w-2 h-2 rounded-full bg-amber-500";
      if (mobileDot) mobileDot.className = "w-1.5 h-1.5 rounded-full bg-amber-500";
      if (label) label.innerText = "GNS3 Live";
      if (badge) {
        badge.className = "text-[10px] px-2 py-0.5 rounded bg-amber-950/60 text-amber-300 border border-amber-800/80 font-mono";
        badge.innerText = "Offline";
      }
      if (detail) {
        detail.className = "text-[11px] font-mono text-amber-400";
        detail.innerText = st.message || "GNS3 Server unreachable";
      }
    }
    return st;
  } catch (err) {
    console.error("Failed checking GNS3 status:", err);
    return { connected: false, message: err.message };
  }
}

async function openGns3Modal() {
  const countEl = document.getElementById("gns3-node-count-pill");
  if (countEl) {
    const nodesLen = Array.isArray(canvasNodes) ? canvasNodes.length : 0;
    const linksLen = Array.isArray(canvasLinks) ? canvasLinks.length : 0;
    countEl.innerText = `${nodesLen} Devices | ${linksLen} Links`;
  }

  const errBox = document.getElementById("gns3-error-box");
  const resBox = document.getElementById("gns3-result-box");
  const fb = document.getElementById("gns3-settings-feedback");
  if (errBox) errBox.classList.add("hidden");
  if (resBox) resBox.classList.add("hidden");
  if (fb) fb.innerText = "";

  const modal = document.getElementById("gns3Modal");
  if (modal) modal.classList.remove("hidden");

  await loadGns3Status();
}

function closeGns3Modal() {
  const modal = document.getElementById("gns3Modal");
  if (modal) modal.classList.add("hidden");
}

async function saveGns3Settings() {
  const urlInput = document.getElementById("gns3-server-url-input");
  const userInput = document.getElementById("gns3-username-input");
  const passInput = document.getElementById("gns3-password-input");
  const fb = document.getElementById("gns3-settings-feedback");

  const serverUrl = urlInput ? urlInput.value.trim() : "http://127.0.0.1:3080";
  const username = userInput ? userInput.value.trim() : "";
  const password = passInput ? passInput.value : "";

  if (fb) {
    fb.className = "text-[11px] font-mono text-slate-400";
    fb.innerText = "Saving & testing...";
  }

  try {
    const res = await fetch("/api/gns3/settings", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${authToken}`
      },
      body: JSON.stringify({
        server_url: serverUrl,
        username,
        password
      })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);

    const st = await loadGns3Status();
    if (fb) {
      if (st.connected) {
        fb.className = "text-[11px] font-mono text-emerald-400";
        fb.innerText = `Connected to GNS3 ${st.version || ""}`.trim();
      } else {
        fb.className = "text-[11px] font-mono text-amber-400";
        fb.innerText = `Saved, but server offline (${st.message || "unreachable"})`;
      }
    }
  } catch (err) {
    if (fb) {
      fb.className = "text-[11px] font-mono text-red-400";
      fb.innerText = `Error: ${err.message}`;
    }
  }
}

async function pushTopologyToGns3() {
  const nameInput = document.getElementById("gns3-project-name-input");
  const urlInput = document.getElementById("gns3-server-url-input");
  const autoStartEl = document.getElementById("gns3-auto-start");
  const pushConfigsEl = document.getElementById("gns3-push-configs");
  const syncBtn = document.getElementById("gns3-sync-btn");
  const errBox = document.getElementById("gns3-error-box");
  const resBox = document.getElementById("gns3-result-box");
  const resMeta = document.getElementById("gns3-result-meta");
  const resSummary = document.getElementById("gns3-result-summary");
  const linkWrap = document.getElementById("gns3-webui-link-wrap");

  if (errBox) errBox.classList.add("hidden");
  if (resBox) resBox.classList.add("hidden");

  const projectName = (nameInput ? nameInput.value.trim() : "") || "NetForge_Live_Topology";
  const serverUrl = urlInput ? urlInput.value.trim() : null;
  const autoStart = autoStartEl ? Boolean(autoStartEl.checked) : true;
  const pushConfigs = pushConfigsEl ? Boolean(pushConfigsEl.checked) : true;

  if (syncBtn) {
    syncBtn.disabled = true;
    syncBtn.innerHTML = "<span>Syncing to GNS3...</span>";
  }

  try {
    const res = await fetch("/api/gns3/sync", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${authToken}`
      },
      body: JSON.stringify({
        project_name: projectName,
        server_url: serverUrl || null,
        auto_start: autoStart,
        push_configs: pushConfigs
      })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);

    const configsPushed = data.configs_pushed ?? 0;
    if (resMeta) resMeta.innerText = `ID: ${data.project_id || "-"}`;
    if (resSummary) {
      resSummary.innerText = `Created project "${data.project_name || projectName}" with ${data.nodes_created || 0} nodes, ${data.links_created || 0} links, and ${configsPushed} console config(s) pushed${autoStart ? " (nodes started)" : ""}.`;
    }
    if (linkWrap) {
      if (data.web_ui_url) {
        const safeUrl = escapeHtml(data.web_ui_url);
        linkWrap.innerHTML = `<a href="${safeUrl}" target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-emerald-700 hover:bg-emerald-600 text-white text-xs font-semibold transition-colors">Open GNS3 Web UI Project &rarr;</a>`;
      } else {
        linkWrap.innerHTML = "";
      }
    }
    if (resBox) resBox.classList.remove("hidden");
    notify(`Synced ${data.nodes_created || 0} nodes, ${data.links_created || 0} links (${configsPushed} configs pushed) to GNS3.`, "success");
    await loadGns3Status();
  } catch (err) {
    if (errBox) {
      errBox.innerText = err.message || "Failed to sync topology to GNS3.";
      errBox.classList.remove("hidden");
    }
    notify(`GNS3 sync failed: ${err.message}`, "error");
  } finally {
    if (syncBtn) {
      syncBtn.disabled = false;
      syncBtn.innerHTML = "<span>Push &amp; Sync to GNS3</span>";
    }
  }
}

document.addEventListener("DOMContentLoaded", () => {
  loadGns3Status();
});

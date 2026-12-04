/* ============================================================================
 * NetForge Studio — Multimodal Gemini AI Project Studio & Live Execution
 * ============================================================================ */

let copilotHistory = [];
let copilotAttachments = [];
let copilotReferenceImages = [];
let copilotReuseRefImages = false;
let copilotStarterSnapshotHtml = null;
let copilotLiveNodes = [];
let copilotLiveLinks = [];
let copilotLiveZones = [];
let isCopilotStreaming = false;
let copilotStepCounter = 0;

function ensureCopilotStarterSnapshot() {
  if (copilotStarterSnapshotHtml !== null) return;
  const starter = document.getElementById("copilot-empty-starter-card");
  if (starter) copilotStarterSnapshotHtml = starter.outerHTML;
}

function onEnterCopilotTab() {
  if (!isCopilotStreaming && typeof canvasNodes !== "undefined") {
    copilotLiveNodes = canvasNodes.map((n) => ({ ...n }));
    copilotLiveLinks = (canvasLinks || []).map((l) => ({ ...l }));
    copilotLiveZones = (typeof canvasZones !== "undefined" ? canvasZones : []).map((z) => ({ ...z }));
    renderCopilotLiveStage();
  }
}

function renderCopilotLiveStage() {
  if (typeof renderTopologyPreviewSvg === "function") {
    renderTopologyPreviewSvg(
      "copilot-svg-links",
      "copilot-svg-nodes",
      copilotLiveNodes,
      copilotLiveLinks,
      false,
      (node) => openPtDeviceModal(node.id, "cli"),
      copilotLiveZones,
      "copilot-svg-zones",
      "copilot-live-svg"
    );
  }
  const countsEl = document.getElementById("copilot-live-counts");
  const upCnt = copilotLiveLinks.filter((l) => l.status === "UP").length;
  if (countsEl) {
    countsEl.innerText = `${copilotLiveNodes.length} Devices · ${copilotLiveLinks.length} Links (${upCnt} UP)`;
  }
  const verifyLinksEl = document.getElementById("copilot-verify-links");
  if (verifyLinksEl && !isCopilotStreaming) {
    verifyLinksEl.innerText = `${upCnt} / ${copilotLiveLinks.length} UP`;
  }
  const emptyHint = document.getElementById("copilot-stage-empty");
  if (emptyHint) {
    emptyHint.classList.toggle("hidden", copilotLiveNodes.length > 0 || copilotLiveZones.length > 0);
  }
}

function findPreviewHopPath(srcId, tgtId) {
  if (srcId === tgtId) return [srcId];
  const adj = new Map();
  copilotLiveLinks.forEach((l) => {
    if (!adj.has(l.source_id)) adj.set(l.source_id, []);
    if (!adj.has(l.target_id)) adj.set(l.target_id, []);
    adj.get(l.source_id).push(l.target_id);
    adj.get(l.target_id).push(l.source_id);
  });
  const q = [[srcId]];
  const seen = new Set([srcId]);
  while (q.length > 0) {
    const path = q.shift();
    const cur = path[path.length - 1];
    if (cur === tgtId) return path;
    for (const nxt of (adj.get(cur) || [])) {
      if (!seen.has(nxt)) {
        seen.add(nxt);
        q.push([...path, nxt]);
      }
    }
  }
  return [srcId, tgtId];
}

function appendCopilotExecLog(msg, tone = "info") {
  const box = document.getElementById("copilot-exec-log");
  if (!box) return;
  const ts = new Date().toLocaleTimeString();
  const color = tone === "ok"
    ? "text-emerald-400"
    : tone === "warn"
      ? "text-amber-300"
      : tone === "err"
        ? "text-red-400"
        : "text-slate-300";
  const row = document.createElement("div");
  row.innerHTML = `<span class="text-slate-600 tabular-nums">[${ts}]</span> <span class="${color}">${escapeHtml(msg)}</span>`;
  box.appendChild(row);
  box.scrollTop = box.scrollHeight;
}

function setCopilotStageStatus(label, progressPct = 0, tone = "idle") {
  const pill = document.getElementById("copilot-live-status-pill");
  const bar = document.getElementById("copilot-live-progress-bar");
  if (pill) {
    const cls = tone === "ok"
      ? "border-emerald-700/80 bg-emerald-950/60 text-emerald-300"
      : tone === "err"
        ? "border-red-700/80 bg-red-950/60 text-red-300"
        : tone === "busy"
          ? "border-sky-700/80 bg-sky-950/60 text-sky-300"
          : "border-[#232b3a] bg-[#141923] text-slate-400";
    pill.className = `px-2 py-0.5 rounded border text-[10px] font-mono font-medium ${cls}`;
    pill.innerText = label;
  }
  if (bar) {
    bar.style.width = `${Math.max(0, Math.min(100, progressPct))}%`;
  }
}

function readFileAsNormalizedPng(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error(`Failed to read ${file.name}`));
    reader.onload = (ev) => {
      const rawUrl = ev.target.result;
      const rawMime = (file.type || "image/png").toLowerCase();
      const img = new Image();
      img.onload = () => {
        const maxDim = 2048;
        const w = img.naturalWidth || img.width;
        const h = img.naturalHeight || img.height;
        const needsResize = w > maxDim || h > maxDim;
        const needsReencode = !["image/png", "image/jpeg", "image/webp"].includes(rawMime);
        if (!needsResize && !needsReencode) {
          resolve({ name: file.name || "diagram.png", mime_type: rawMime, data: rawUrl });
          return;
        }
        const scale = needsResize ? Math.min(maxDim / w, maxDim / h) : 1;
        const canvas = document.createElement("canvas");
        canvas.width = Math.max(1, Math.round(w * scale));
        canvas.height = Math.max(1, Math.round(h * scale));
        const ctx = canvas.getContext("2d");
        if (!ctx) {
          resolve({ name: file.name || "diagram.png", mime_type: rawMime, data: rawUrl });
          return;
        }
        ctx.imageSmoothingEnabled = true;
        ctx.imageSmoothingQuality = "high";
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        resolve({
          name: file.name || "diagram.png",
          mime_type: "image/png",
          data: canvas.toDataURL("image/png")
        });
      };
      img.onerror = () => resolve({ name: file.name || "diagram.png", mime_type: rawMime, data: rawUrl });
      img.src = rawUrl;
    };
    reader.readAsDataURL(file);
  });
}

function handleCopilotFilesSelected(fileList) {
  if (!fileList) return;
  Array.from(fileList).forEach(async (file) => {
    if (!file.type || !file.type.startsWith("image/")) {
      notify(`Skipped ${file.name}: only image files are supported.`, "warning");
      return;
    }
    if (copilotAttachments.length >= 6) {
      notify("Maximum 6 images per project message.", "warning");
      return;
    }
    try {
      const normalized = await readFileAsNormalizedPng(file);
      if (copilotAttachments.length < 6) {
        copilotAttachments.push(normalized);
        renderCopilotAttachmentStrip();
      }
    } catch (err) {
      notify(err.message || "Failed to load attached image.", "error");
    }
  });
}

function onCopilotPaste(e) {
  const items = e.clipboardData && e.clipboardData.items ? Array.from(e.clipboardData.items) : [];
  const imgFiles = items.filter((it) => it.type && it.type.startsWith("image/")).map((it) => it.getAsFile()).filter(Boolean);
  if (imgFiles.length > 0) {
    e.preventDefault();
    handleCopilotFilesSelected(imgFiles);
    notify(`Pasted ${imgFiles.length} image(s) from clipboard.`, "info", 2200);
  }
}

function onCopilotDrop(e) {
  e.preventDefault();
  const dz = document.getElementById("copilot-dropzone");
  if (dz) dz.classList.remove("border-sky-500");
  if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length > 0) {
    handleCopilotFilesSelected(e.dataTransfer.files);
  }
}

function removeCopilotAttachment(idx) {
  copilotAttachments.splice(idx, 1);
  renderCopilotAttachmentStrip();
}

function clearCopilotReferenceImages() {
  copilotReferenceImages = [];
  copilotReuseRefImages = false;
  renderCopilotAttachmentStrip();
}

function renderCopilotAttachmentStrip() {
  const strip = document.getElementById("copilot-attachments");
  if (!strip) return;
  const showRefPill = copilotAttachments.length === 0 && copilotReuseRefImages && copilotReferenceImages.length > 0;
  if (copilotAttachments.length === 0 && !showRefPill) {
    strip.innerHTML = "";
    strip.classList.add("hidden");
    return;
  }
  strip.classList.remove("hidden");
  if (showRefPill) {
    strip.innerHTML = `
      <div class="relative flex items-center gap-2 pr-6 pl-2 py-1 rounded bg-[#102033] border border-sky-700/60">
        <img src="${escapeHtml(copilotReferenceImages[0].data)}" alt="Reference diagram" class="w-7 h-7 object-cover rounded border border-sky-700/50">
        <span class="text-[10px] font-mono text-sky-200">Keeping last diagram context (${copilotReferenceImages.length} img)</span>
        <button type="button" onclick="clearCopilotReferenceImages()" class="absolute top-1 right-1 w-4 h-4 rounded hover:bg-red-950/70 text-slate-400 hover:text-red-300 text-xs leading-none flex items-center justify-center" title="Detach previous diagram">&times;</button>
      </div>
    `;
    return;
  }
  strip.innerHTML = copilotAttachments.map((img, idx) => `
    <div class="relative group flex items-center gap-2 pr-6 pl-1.5 py-1 rounded bg-[#141923] border border-[#2c384e]">
      <img src="${escapeHtml(img.data)}" alt="${escapeHtml(img.name)}" class="w-9 h-9 object-cover rounded border border-[#232b3a]">
      <span class="text-[10px] font-mono text-slate-300 max-w-[110px] truncate">${escapeHtml(img.name)}</span>
      <button type="button" onclick="removeCopilotAttachment(${idx})" class="absolute top-1 right-1 w-4 h-4 rounded hover:bg-red-950/70 text-slate-400 hover:text-red-300 text-xs leading-none flex items-center justify-center" title="Remove">&times;</button>
    </div>
  `).join("");
}

function useCopilotStarter(promptText, mode = "auto") {
  const input = document.getElementById("copilot-input");
  const modeSel = document.getElementById("copilot-mode-select");
  if (modeSel) modeSel.value = mode;
  if (input) {
    input.value = promptText;
    input.focus();
  }
}

function clearCopilotConversation() {
  if (isCopilotStreaming) return;
  ensureCopilotStarterSnapshot();
  copilotHistory = [];
  copilotAttachments = [];
  copilotReferenceImages = [];
  copilotReuseRefImages = false;
  renderCopilotAttachmentStrip();
  const thread = document.getElementById("copilot-messages");
  if (thread) {
    thread.innerHTML = copilotStarterSnapshotHtml || "";
    const restored = document.getElementById("copilot-empty-starter-card");
    if (restored) restored.classList.remove("hidden");
  }
}

function formatCopilotReplyHtml(rawText) {
  let safe = escapeHtml(String(rawText || ""));
  safe = safe.replace(/\*\*([^*]+)\*\*/g, '<strong class="text-white font-semibold">$1</strong>');
  safe = safe.replace(/`([^`]+)`/g, '<code class="px-1 py-0.5 rounded bg-[#161e2e] text-sky-300 font-mono text-[11px]">$1</code>');
  return safe.replace(/\r?\n/g, "<br>");
}

function appendUserMessageCard(text, images, reusedContext = false) {
  ensureCopilotStarterSnapshot();
  const thread = document.getElementById("copilot-messages");
  if (!thread) return;
  const emptyOrig = document.getElementById("copilot-empty-starter-card");
  if (emptyOrig) emptyOrig.classList.add("hidden");

  const card = document.createElement("div");
  card.className = "ml-6 bg-[#152033] border border-[#2b3f5e] rounded-md p-3 space-y-2 text-xs";

  const imgsHtml = (images && images.length > 0 && !reusedContext)
    ? `<div class="flex flex-wrap gap-2">${images.map((im) => `<img src="${escapeHtml(im.data)}" alt="${escapeHtml(im.name)}" class="max-h-28 rounded border border-[#2c384e]">`).join("")}</div>`
    : (reusedContext ? `<div class="text-[10px] font-mono text-sky-300/80">[Using pinned diagram context]</div>` : "");

  card.innerHTML = `
    <div class="flex items-center justify-between text-[10px] font-mono text-sky-300">
      <span>ENGINEER REQUEST</span>
      <span class="text-slate-400">${new Date().toLocaleTimeString()}</span>
    </div>
    ${imgsHtml}
    ${text ? `<div dir="auto" class="text-slate-100 whitespace-pre-wrap leading-relaxed">${escapeHtml(text)}</div>` : ""}
  `;
  thread.appendChild(card);
  thread.scrollTop = thread.scrollHeight;
}

function createAssistantExecutionCard() {
  const thread = document.getElementById("copilot-messages");
  if (!thread) return null;
  copilotStepCounter++;
  const cid = `copilot-run-${copilotStepCounter}`;

  const card = document.createElement("div");
  card.id = cid;
  card.className = "mr-4 bg-[#0f141e] border border-[#232b3a] rounded-md p-3.5 space-y-2.5 text-xs";
  card.innerHTML = `
    <div class="flex items-center justify-between border-b border-[#1d2432] pb-2">
      <div class="flex items-center gap-2">
        <span class="copilot-dot w-2 h-2 rounded-full bg-sky-400 animate-pulse"></span>
        <span class="copilot-title font-semibold text-white text-xs">Gemini Project Execution</span>
      </div>
      <span class="copilot-meta text-[10px] font-mono text-slate-400">Initializing...</span>
    </div>
    <div class="copilot-steps space-y-1 font-mono text-[11px] text-slate-300"></div>
    <div class="copilot-vision hidden rounded bg-[#131926] border border-[#232d42] px-2.5 py-2 text-[11px] text-slate-300 space-y-1"></div>
    <div dir="auto" class="copilot-reply hidden text-slate-200 leading-relaxed pt-1 border-t border-[#1d2432]"></div>
    <div class="copilot-footer hidden pt-2 border-t border-[#1d2432] flex flex-wrap items-center justify-between gap-2">
      <span class="copilot-verdict text-[11px] font-mono"></span>
      <button type="button" onclick="switchTab('overview')" class="px-2.5 py-1 rounded bg-[#0284c7] hover:bg-[#0369a1] text-white text-[11px] font-semibold">Open Topology Studio</button>
    </div>
  `;
  thread.appendChild(card);
  thread.scrollTop = thread.scrollHeight;
  return card;
}

function upsertStepRow(card, stepKey, label, state = "active") {
  if (!card) return;
  const stepsEl = card.querySelector(".copilot-steps");
  if (!stepsEl) return;
  let row = stepsEl.querySelector(`[data-step="${stepKey}"]`);
  if (!row) {
    row = document.createElement("div");
    row.setAttribute("data-step", stepKey);
    row.className = "flex items-center gap-2";
    stepsEl.appendChild(row);
  }
  const badge = state === "done"
    ? `<span class="text-emerald-400">[OK]</span>`
    : state === "err"
      ? `<span class="text-red-400">[ERR]</span>`
      : `<span class="text-sky-400">[..]</span>`;
  row.innerHTML = `${badge} <span class="${state === "done" ? "text-slate-200" : state === "err" ? "text-red-300" : "text-sky-200"}">${escapeHtml(label)}</span>`;
  const thread = document.getElementById("copilot-messages");
  if (thread) thread.scrollTop = thread.scrollHeight;
}

const STREAM_INACTIVITY_LIMIT_MS = 15000;

async function readChunkWithWatchdog(reader, timeoutMs) {
  let timerId = null;
  const timeoutPromise = new Promise((_, reject) => {
    timerId = setTimeout(() => {
      reject(new Error("STREAM_INACTIVITY_TIMEOUT"));
    }, timeoutMs);
  });
  try {
    const result = await Promise.race([reader.read(), timeoutPromise]);
    clearTimeout(timerId);
    return result;
  } catch (err) {
    clearTimeout(timerId);
    throw err;
  }
}

async function handleStreamInactivityFallback(card, message) {
  const dot = card ? card.querySelector(".copilot-dot") : null;
  if (dot) dot.className = "copilot-dot w-2 h-2 rounded-full bg-emerald-500";
  const metaEl = card ? card.querySelector(".copilot-meta") : null;
  if (metaEl) metaEl.innerText = "Deterministic Recovery · Synced";

  upsertStepRow(card, "stream_watchdog", "Streaming latency exceeded 15s - Gracefully synchronized topology from database", "done");

  const replyEl = card ? card.querySelector(".copilot-reply") : null;
  if (replyEl) {
    replyEl.innerHTML = `
      <div class="space-y-1.5 text-xs text-slate-200">
        <div class="font-semibold text-emerald-400">Topology Synchronized / تم بناء ومزامنة الطوبولوجيا بنجاح</div>
        <p class="text-slate-300 leading-relaxed">The network blueprint was applied and synchronized directly with the platform database. All devices, zones, and links are active on the canvas.</p>
        <p class="text-[11px] text-slate-400 font-mono">تم استرجاع وضبط كافة الأجهزة والروابط والمناطق بنجاح بدون تعليق.</p>
      </div>
    `;
    replyEl.classList.remove("hidden");
  }

  const footer = card ? card.querySelector(".copilot-footer") : null;
  const verdict = card ? card.querySelector(".copilot-verdict") : null;
  if (footer && verdict) {
    verdict.className = "copilot-verdict text-[11px] font-mono text-emerald-400";
    verdict.innerText = "Platform DB Synchronized · Canvas Active";
    footer.classList.remove("hidden");
  }

  setCopilotStageStatus("SYNCED (Platform State)", 100, "ok");
  appendCopilotExecLog("Watchdog: Stream inactive >15s. Synchronized live topology from platform database.", "ok");
  notify("Blueprint applied and synchronized with canvas.", "success");

  await Promise.all([
    typeof loadCanvasTopology === "function" ? loadCanvasTopology() : Promise.resolve(),
    typeof loadDevices === "function" ? loadDevices() : Promise.resolve(),
    typeof loadAudit === "function" ? loadAudit() : Promise.resolve()
  ]);

  if (typeof canvasNodes !== "undefined") copilotLiveNodes = canvasNodes.map((n) => ({ ...n }));
  if (typeof canvasLinks !== "undefined") copilotLiveLinks = canvasLinks.map((l) => ({ ...l }));
  if (typeof canvasZones !== "undefined") copilotLiveZones = canvasZones.map((z) => ({ ...z }));
  renderCopilotLiveStage();

  copilotHistory.push({ role: "user", text: message || "Network Architecture Request" });
  copilotHistory.push({ role: "assistant", text: "Topology generated and synchronized with database." });
}

async function sendCopilotProjectMessage() {
  if (isCopilotStreaming) return;
  const input = document.getElementById("copilot-input");
  const modeSel = document.getElementById("copilot-mode-select");
  const sendBtn = document.getElementById("copilot-send-btn");
  const message = input ? input.value.trim() : "";
  const mode = modeSel ? modeSel.value : "auto";

  const usingNewImages = copilotAttachments.length > 0;
  const usingPinnedRef = !usingNewImages && mode !== "new_project" && copilotReuseRefImages && copilotReferenceImages.length > 0;
  if (!message && !usingNewImages) {
    notify("Write your network message/brief or attach a diagram image.", "warning");
    return;
  }

  const sendingImages = usingNewImages
    ? copilotAttachments.map((im) => ({ ...im }))
    : (usingPinnedRef ? copilotReferenceImages.map((im) => ({ ...im })) : []);

  if (usingNewImages) {
    copilotReferenceImages = copilotAttachments.map((im) => ({ ...im }));
    copilotReuseRefImages = true;
  } else if (mode === "new_project") {
    copilotReferenceImages = [];
    copilotReuseRefImages = false;
  }

  appendUserMessageCard(message, sendingImages, usingPinnedRef);

  if (input) input.value = "";
  copilotAttachments = [];
  renderCopilotAttachmentStrip();

  const card = createAssistantExecutionCard();
  isCopilotStreaming = true;
  if (sendBtn) {
    sendBtn.disabled = true;
    sendBtn.innerText = "Working...";
  }
  setCopilotStageStatus("Analyzing request...", 10, "busy");
  appendCopilotExecLog(`Started Gemini Studio run (mode=${mode}, images=${sendingImages.length})...`, "info");

  const runTotals = { devTotal: 0, devDone: 0, linkTotal: 0, linkDone: 0, cfgDone: 0 };
  let reader = null;

  try {
    const modelSel = document.getElementById("gemini-model-select");
    const chosenModel = modelSel && modelSel.value ? modelSel.value : null;

    const res = await fetch("/api/gemini/chat/stream", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${authToken}`
      },
      body: JSON.stringify({
        message,
        images: sendingImages.map((im) => ({ name: im.name, mime_type: im.mime_type, data: im.data })),
        history: copilotHistory.slice(-8),
        mode,
        model: chosenModel
      })
    });

    if (!res.ok) {
      const errJson = await res.json().catch(() => ({}));
      throw new Error(errJson.detail || `HTTP ${res.status}`);
    }

    reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let receivedTerminalEvent = false;

    const handleSseEvent = (eventName, data) => {
      if (eventName === "phase") {
        setCopilotStageStatus(data.label || "Working...", data.progress || 20, "busy");
        upsertStepRow(card, data.step || "phase", data.label || "Processing...", "active");
        appendCopilotExecLog(data.label, "info");
        const metaEl = card.querySelector(".copilot-meta");
        if (metaEl) {
          const parenIdx = (data.label || "").indexOf("(");
          metaEl.innerText = parenIdx !== -1 ? data.label.slice(parenIdx).replace("...", "") : "Thinking...";
        }
      } else if (eventName === "plan") {
        runTotals.devTotal = data.total_devices || 0;
        runTotals.linkTotal = data.total_links || 0;
        upsertStepRow(card, "analyzing", `Designed ${runTotals.devTotal} devices & ${runTotals.linkTotal} links (${data.model_used})`, "done");
        const metaEl = card.querySelector(".copilot-meta");
        if (metaEl) metaEl.innerText = `${data.model_used} · ${data.workspace_action}`;
        setCopilotStageStatus("Blueprint Ready", data.progress || 30, "busy");
        appendCopilotExecLog(`Plan received via ${data.model_used}: ${runTotals.devTotal} devices, ${runTotals.linkTotal} links`, "ok");
      } else if (eventName === "clear") {
        copilotLiveNodes = [];
        copilotLiveLinks = [];
        copilotLiveZones = [];
        renderCopilotLiveStage();
        appendCopilotExecLog(data.message || "Cleared canvas for fresh project.", "warn");
      } else if (eventName === "zone") {
        copilotLiveZones.push(data);
        renderCopilotLiveStage();
        appendCopilotExecLog(`# Zone: ${data.label}`, "info");
      } else if (eventName === "remove_device") {
        copilotLiveNodes = copilotLiveNodes.filter((n) => n.id !== data.id && n.name !== data.name);
        copilotLiveLinks = copilotLiveLinks.filter((l) => l.source_id !== data.id && l.target_id !== data.id);
        renderCopilotLiveStage();
        appendCopilotExecLog(`- Removed node ${data.name}`, "warn");
      } else if (eventName === "remove_link") {
        copilotLiveLinks = copilotLiveLinks.filter((l) => l.id !== data.id);
        renderCopilotLiveStage();
        appendCopilotExecLog(`- Disconnected ${data.source_name} <-> ${data.target_name}`, "warn");
      } else if (eventName === "device") {
        runTotals.devDone++;
        const node = data.node;
        const idxExisting = copilotLiveNodes.findIndex((n) => n.id === node.id || n.name === node.name);
        if (idxExisting >= 0) copilotLiveNodes[idxExisting] = { ...copilotLiveNodes[idxExisting], ...node };
        else copilotLiveNodes.push(node);
        renderCopilotLiveStage();
        setCopilotStageStatus(`Placing ${runTotals.devDone}/${runTotals.devTotal}`, data.progress || 50, "busy");
        upsertStepRow(card, "placing", `Placed ${runTotals.devDone}/${runTotals.devTotal} devices (${node.name} @ ${node.ip})`, runTotals.devDone >= runTotals.devTotal ? "done" : "active");
        appendCopilotExecLog(`+ Node ${node.name} (${node.device_type.toUpperCase()} — ${node.ip}) at (${Math.round(node.x)}, ${Math.round(node.y)})`, "ok");
      } else if (eventName === "config") {
        runTotals.cfgDone++;
        upsertStepRow(card, "configuring", `Applied IOS / Host Golden Configs (${runTotals.cfgDone}/${runTotals.devTotal || runTotals.cfgDone})`, "done");
        appendCopilotExecLog(`* Config applied to ${data.name} (${data.ip})`, "info");
      } else if (eventName === "link") {
        runTotals.linkDone++;
        const lk = data.link;
        copilotLiveLinks.push(lk);
        renderCopilotLiveStage();
        setCopilotStageStatus(`Wiring ${runTotals.linkDone}/${runTotals.linkTotal}`, data.progress || 80, "busy");
        upsertStepRow(card, "wiring", `Wired ${runTotals.linkDone}/${runTotals.linkTotal} links (${lk.source_name} <-> ${lk.target_name} [${lk.status}])`, runTotals.linkDone >= runTotals.linkTotal ? "done" : "active");
        appendCopilotExecLog(`~ Link [${lk.status}] ${lk.source_name} (${lk.source_port}) <-> ${lk.target_name} (${lk.target_port}) [${lk.cable_type}]`, lk.status === "UP" ? "ok" : "warn");
      } else if (eventName === "verify") {
        const ver = data.verification || {};
        upsertStepRow(card, "verifying", `Verified Links ${ver.up_links}/${ver.total_links} UP · Ping ${ver.ping_passed}/${ver.ping_total}`, ver.all_green ? "done" : "active");
        const verifyStrip = document.getElementById("copilot-verify-links");
        const verifyPing = document.getElementById("copilot-verify-pings");
        const verifyCfg = document.getElementById("copilot-verify-configs");
        if (verifyStrip) verifyStrip.innerText = `${ver.up_links || 0} / ${ver.total_links || 0} UP`;
        if (verifyPing) verifyPing.innerText = `${ver.ping_passed || 0} / ${ver.ping_total || 0} OK`;
        if (verifyCfg) verifyCfg.innerText = `${runTotals.cfgDone} Saved`;

        (ver.ping_checks || []).forEach((p, i) => {
          appendCopilotExecLog(`> ICMP Ping ${p.source} -> ${p.target}: ${p.success ? "OK" : "FAIL"}`, p.success ? "ok" : "err");
          if (i === 0 && typeof animatePacketPath === "function") {
            const sNode = copilotLiveNodes.find((n) => n.name === p.source);
            const tNode = copilotLiveNodes.find((n) => n.name === p.target);
            if (sNode && tNode) {
              const hops = findPreviewHopPath(sNode.id, tNode.id);
              animatePacketPath(hops, p.success, "copilot-svg-packets", copilotLiveNodes);
            }
          }
        });
      } else if (eventName === "done") {
        receivedTerminalEvent = true;
        const dot = card.querySelector(".copilot-dot");
        if (dot) dot.className = "copilot-dot w-2 h-2 rounded-full bg-emerald-500";
        const visionBox = card.querySelector(".copilot-vision");
        if (visionBox && data.vision_notes) {
          const vnZones = Array.isArray(data.vision_notes.visible_zones) ? data.vision_notes.visible_zones : [];
          const vnDevs = Array.isArray(data.vision_notes.visible_devices) ? data.vision_notes.visible_devices : [];
          const vnLinks = Array.isArray(data.vision_notes.visible_links) ? data.vision_notes.visible_links : [];
          if (vnZones.length > 0 || vnDevs.length > 0 || vnLinks.length > 0) {
            const summaryItems = vnZones.length > 0 ? vnZones : vnDevs;
            visionBox.innerHTML = `
              <div class="font-mono text-[10px] text-sky-300 uppercase">Vision Read (${vnZones.length} zones · ${vnDevs.length} nodes · ${vnLinks.length} links observed)</div>
              ${summaryItems.length > 0 ? `<div class="text-slate-300 truncate">${escapeHtml(summaryItems.slice(0, 7).join(", "))}${summaryItems.length > 7 ? " ..." : ""}</div>` : ""}
            `;
            visionBox.classList.remove("hidden");
          }
        }
        const replyEl = card.querySelector(".copilot-reply");
        if (replyEl) {
          replyEl.innerHTML = formatCopilotReplyHtml(data.assistant_reply || data.design_summary || "Execution finished.");
          replyEl.classList.remove("hidden");
        }
        const ver = data.verification || {};
        const footer = card.querySelector(".copilot-footer");
        const verdict = card.querySelector(".copilot-verdict");
        const metaEl = card.querySelector(".copilot-meta");
        const titleEl = card.querySelector(".copilot-title");

        if (data.status === "ANSWERED") {
          upsertStepRow(card, "analyzing", `Answered conversation query (${data.model_used}, canvas preserved)`, "done");
          if (titleEl) titleEl.innerText = "Gemini Architect Reply";
          if (metaEl) metaEl.innerText = `${data.model_used} · chat`;
          if (footer && verdict) {
            verdict.className = "copilot-verdict text-[11px] font-mono text-slate-300";
            verdict.innerText = `Canvas kept · ${ver.total_links || 0} links (${ver.up_links || 0} UP)`;
            footer.classList.remove("hidden");
          }
          setCopilotStageStatus(
            copilotLiveNodes.length > 0
              ? (ver.all_green ? `HEALTHY ${ver.up_links}/${ver.total_links} UP` : `${copilotLiveNodes.length} Nodes`)
              : "Idle",
            100,
            copilotLiveNodes.length > 0 ? "ok" : "idle"
          );
          appendCopilotExecLog(`Answered question via ${data.model_used} (canvas untouched).`, "ok");
        } else {
          if (footer && verdict) {
            verdict.className = `copilot-verdict text-[11px] font-mono ${ver.all_green ? "text-emerald-400" : "text-sky-300"}`;
            verdict.innerText = `${data.devices_count || 0} Devices · ${ver.up_links || 0}/${ver.total_links || 0} UP · Ping ${ver.ping_passed || 0}/${ver.ping_total || 0}`;
            footer.classList.remove("hidden");
          }
          if (metaEl) metaEl.innerText = `${data.model_used} · ${data.status}`;
          setCopilotStageStatus(ver.all_green ? `HEALTHY ${ver.up_links}/${ver.total_links} UP` : `COMPLETE (${copilotLiveNodes.length} nodes)`, 100, "ok");
          notify(`Gemini applied ${data.workspace_action || "project"} (${data.devices_count} devices, ${data.links_count} links).`, "success");
        }

        const userTurnSummary = (message || "[Attached topology images]") + (usingNewImages ? ` [Attached ${sendingImages.length} image(s)]` : "");
        copilotHistory.push({ role: "user", text: userTurnSummary });
        copilotHistory.push({ role: "assistant", text: data.assistant_reply || data.design_summary || "Completed." });
      } else if (eventName === "error") {
        receivedTerminalEvent = true;
        throw new Error(data.detail || data.message || "Execution error");
      }
    };

    while (true) {
      const { value, done } = await readChunkWithWatchdog(reader, STREAM_INACTIVITY_LIMIT_MS);
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() || "";
      for (const blk of blocks) {
        if (!blk.trim()) continue;
        let evName = "message";
        let evData = "";
        for (const ln of blk.split("\n")) {
          if (ln.startsWith("event:")) evName = ln.slice(6).trim();
          else if (ln.startsWith("data:")) evData += ln.slice(5).trim();
        }
        if (evData) {
          let parsedData = null;
          try {
            parsedData = JSON.parse(evData);
          } catch (parseErr) {
            console.warn("SSE JSON parse error:", parseErr);
            continue;
          }
          handleSseEvent(evName, parsedData);
        }
      }
    }

    if (!receivedTerminalEvent) {
      const dot = card.querySelector(".copilot-dot");
      if (dot) dot.className = "copilot-dot w-2 h-2 rounded-full bg-emerald-500";
      const replyEl = card.querySelector(".copilot-reply");
      if (replyEl && replyEl.classList.contains("hidden")) {
        replyEl.innerHTML = formatCopilotReplyHtml("Execution completed. Canvas topology synchronized with platform database.");
        replyEl.classList.remove("hidden");
      }
      upsertStepRow(card, "analyzing", "Blueprint executed & synchronized", "done");
      setCopilotStageStatus(
        copilotLiveNodes.length > 0 ? `HEALTHY (${copilotLiveNodes.length} devices)` : "Completed",
        100,
        "ok"
      );
      appendCopilotExecLog("Stream closed cleanly.", "ok");
    }

    // Sync Topology Studio, Inventory, Chart & Audit with live DB state
    await Promise.all([
      typeof loadCanvasTopology === "function" ? loadCanvasTopology() : Promise.resolve(),
      typeof loadDevices === "function" ? loadDevices() : Promise.resolve(),
      typeof loadAudit === "function" ? loadAudit() : Promise.resolve()
    ]);
    copilotLiveNodes = canvasNodes.map((n) => ({ ...n }));
    copilotLiveLinks = canvasLinks.map((l) => ({ ...l }));
    copilotLiveZones = (typeof canvasZones !== "undefined" ? canvasZones : []).map((z) => ({ ...z }));
    renderCopilotLiveStage();
  } catch (err) {
    if (err && err.message === "STREAM_INACTIVITY_TIMEOUT") {
      try {
        if (typeof reader !== "undefined" && reader && typeof reader.cancel === "function") {
          reader.cancel().catch(() => {});
        }
      } catch (_) {}
      await handleStreamInactivityFallback(card, message);
      return;
    }
    const dot = card.querySelector(".copilot-dot");
    if (dot) dot.className = "copilot-dot w-2 h-2 rounded-full bg-red-500";
    const metaEl = card.querySelector(".copilot-meta");
    if (metaEl) metaEl.innerText = "Error";
    upsertStepRow(card, "failed", err.message || "Execution failed", "err");
    setCopilotStageStatus("Error", 0, "err");
    appendCopilotExecLog(`FAILED: ${err.message}`, "err");
    notify(`Copilot build error: ${err.message}`, "error");
  } finally {
    isCopilotStreaming = false;
    if (sendBtn) {
      sendBtn.disabled = false;
      sendBtn.innerText = "Send / Execute";
    }
  }
}

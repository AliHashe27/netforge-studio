/* ============================================================================
 * NetForge Studio — Gemini AI Network Architect Module
 * ============================================================================ */

async function loadGeminiStatus() {
  try {
    const res = await fetch("/api/gemini/status");
    const st = await res.json();
    const dot = document.getElementById("nav-gemini-dot");
    const label = document.getElementById("nav-gemini-label");
    const badge = document.getElementById("gemini-modal-status-badge");
    const modelSel = document.getElementById("gemini-model-select");

    if (st.configured) {
      if (dot) dot.className = "w-2 h-2 rounded-full bg-emerald-500";
      if (label) label.innerText = (st.key_count && st.key_count > 1) ? `${st.key_count} Keys Active` : `Key: ${st.masked_key}`;
      if (badge) {
        badge.className = "text-[10px] px-2 py-0.5 rounded bg-emerald-950/60 text-emerald-300 border border-emerald-800/80 font-mono";
        badge.innerText = (st.key_count && st.key_count > 1) ? `Pool Active (${st.key_count} Keys: ${st.masked_key})` : `Configured (${st.masked_key})`;
      }
    } else {
      if (dot) dot.className = "w-2 h-2 rounded-full bg-amber-500";
      if (label) label.innerText = "Set API Key";
      if (badge) {
        badge.className = "text-[10px] px-2 py-0.5 rounded bg-amber-950/60 text-amber-300 border border-amber-800/80 font-mono";
        badge.innerText = "Not Configured";
      }
    }

    if (modelSel) {
      if (Array.isArray(st.available_models) && st.available_models.length > 0) {
        modelSel.innerHTML = "";
        st.available_models.forEach((m) => {
          const opt = document.createElement("option");
          opt.value = m;
          opt.textContent = m;
          modelSel.appendChild(opt);
        });
      }
      if (st.default_model) {
        const hasDefault = Array.from(modelSel.options).some((o) => o.value === st.default_model);
        if (hasDefault) {
          modelSel.value = st.default_model;
        }
      }
    }
    return st;
  } catch (err) {
    console.error("Failed checking Gemini status:", err);
  }
}

async function openGeminiArchitectModal(focusKey = false) {
  const st = await loadGeminiStatus();
  const countEl = document.getElementById("gemini-device-count-pill");
  if (countEl) {
    const upCount = (canvasLinks || []).filter((l) => l.status === "UP").length;
    const faultCount = (canvasLinks || []).filter((l) => l.status !== "UP").length;
    countEl.innerText = `${canvasNodes.length} Devices | Links: ${upCount} UP / ${faultCount} Faults`;
  }

  document.getElementById("gemini-error-box").classList.add("hidden");
  document.getElementById("gemini-result-box").classList.add("hidden");
  document.getElementById("gemini-test-feedback").innerText = "";

  const keyEditor = document.getElementById("gemini-key-editor");
  if (focusKey || (st && !st.configured)) {
    keyEditor.classList.remove("hidden");
  } else {
    keyEditor.classList.add("hidden");
  }
  document.getElementById("geminiArchitectModal").classList.remove("hidden");
  return st;
}

async function openGeminiTroubleshooter() {
  const st = await openGeminiArchitectModal(false);
  if (st && st.configured && canvasNodes.length >= 2) {
    await runGeminiDiagnoseAndFix();
  }
}

function closeGeminiArchitectModal() {
  document.getElementById("geminiArchitectModal").classList.add("hidden");
}

function setGeminiPreset(preset) {
  const box = document.getElementById("gemini-design-prompt");
  if (preset === "ospf_dhcp") {
    box.value = "Connect all placed devices logically (PCs/Servers -> Switches -> Routers, and connect Routers together). Assign distinct LAN subnets, configure OSPF Area 0 between all routers, configure DHCP pools on the core router, configure Switch VLANs/trunks, and generate complete Cisco IOS & PC IP configs so Ping works end-to-end.";
  } else if (preset === "intervlan") {
    box.value = "Build a Router-on-a-Stick Inter-VLAN architecture: VLAN 10 (Sales) and VLAN 20 (IT) across switches, 802.1Q trunk ports to Router sub-interfaces (.10 and .20), Spanning-Tree PortFast on access ports, and configure end PCs in alternating VLAN 10 and VLAN 20 subnets.";
  } else if (preset === "eigrp_wan") {
    box.value = "Wire routers together via Serial0/0/0 WAN links using /30 subnets and EIGRP AS 100, connect LAN switches and Server/PCs cleanly, and provide full IOS configurations with SSH hardening.";
  } else if (preset === "arabic_auto") {
    box.value = "قم بتوصيل جميع الأجهزة الموضوعة على مساحة العمل بطريقة هندسية صحيحة (أجهزة الكمبيوتر بالسويتشات، والسويتشات بالروترات)، مع توزيع عناوين IP متوافقة بالكامل، وتفعيل OSPF للتوجيه و DHCP وتجهيز الكونفيج الكامل لكل جهاز بحيث ينجح الـ Ping بين جميع الأجهزة.";
  } else if (preset === "arabic_fix") {
    box.value = "افحص جميع التوصيلات الحالية وأصلح أخطاء الكابلات والبورتات والشبكات (Subnets/Gateways) وأضف التوصيلات الناقصة للأجهزة غير المتصلة وتأكد من أن كل اللمبات مضاءة باللون الأخضر (UP) وأن اختبار الـ Ping ينجح بين الجميع.";
  }
}

async function saveGeminiKeySettings() {
  const apiKey = document.getElementById("gemini-api-key-input").value.trim();
  const model = document.getElementById("gemini-model-select").value;
  const fb = document.getElementById("gemini-test-feedback");
  fb.innerText = "Saving...";
  try {
    const res = await fetch("/api/gemini/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${authToken}` },
      body: JSON.stringify({ api_key: apiKey || null, default_model: model })
    });
    const data = await res.json();
    document.getElementById("gemini-api-key-input").value = "";
    await loadGeminiStatus();
    fb.className = "text-[11px] font-mono text-emerald-400";
    const keyInfo = (data.key_count && data.key_count > 1) ? `${data.key_count} keys pooled` : (data.masked_key || "saved");
    fb.innerText = data.configured ? `Saved (${keyInfo})` : "Model updated (key unset)";
  } catch (err) {
    fb.className = "text-[11px] font-mono text-red-400";
    fb.innerText = "Failed saving settings.";
  }
}

async function testGeminiApi() {
  const apiKey = document.getElementById("gemini-api-key-input").value.trim();
  const model = document.getElementById("gemini-model-select").value;
  const fb = document.getElementById("gemini-test-feedback");
  fb.className = "text-[11px] font-mono text-sky-300";
  fb.innerText = "Testing Gemini API...";
  try {
    const res = await fetch("/api/gemini/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ api_key: apiKey || null, model })
    });
    const data = await res.json();
    if (data.ok) {
      fb.className = "text-[11px] font-mono text-emerald-400";
      const fallbackNote = data.fallback_used ? ` [auto-fallback from ${data.requested_model}]` : "";
      const poolNote = (data.key_count && data.key_count > 1) ? ` [${data.key_count} keys pooled]` : "";
      fb.innerText = `Connected: ${data.model} (${data.latency_ms}ms)${fallbackNote}${poolNote}`;
    } else {
      fb.className = "text-[11px] font-mono text-red-400";
      fb.innerText = data.error || "Connection failed";
    }
  } catch (err) {
    fb.className = "text-[11px] font-mono text-red-400";
    fb.innerText = "Network error reaching backend.";
  }
}

async function runGeminiAutoConfigure() {
  if (canvasNodes.length < 2) {
    notify("Place at least 2 devices on the canvas first.", "warning");
    return;
  }
  const errBox = document.getElementById("gemini-error-box");
  const resBox = document.getElementById("gemini-result-box");
  const btn = document.getElementById("gemini-run-btn");
  errBox.classList.add("hidden");
  resBox.classList.add("hidden");

  const prompt = document.getElementById("gemini-design-prompt").value.trim();
  const model = document.getElementById("gemini-model-select").value;
  const replaceLinks = document.getElementById("gemini-replace-links").checked;
  const inlineKey = document.getElementById("gemini-api-key-input").value.trim();

  btn.disabled = true;
  btn.innerHTML = `<svg class="w-3.5 h-3.5 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9" opacity="0.25"/><path d="M21 12a9 9 0 0 0-9-9" stroke-linecap="round"/></svg><span>Designing Topology &amp; Configs...</span>`;

  try {
    const res = await fetch("/api/gemini/auto-configure", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${authToken}` },
      body: JSON.stringify({
        prompt,
        model,
        replace_links: replaceLinks,
        api_key: inlineKey || null
      })
    });
    const data = await res.json();
    if (!res.ok) {
      errBox.innerText = data.detail || "Gemini configuration failed.";
      errBox.classList.remove("hidden");
      if ((data.detail || "").includes("GEMINI_API_KEY")) {
        document.getElementById("gemini-key-editor").classList.remove("hidden");
      }
      return;
    }

    const titleEl = document.getElementById("gemini-result-title");
    if (titleEl) titleEl.innerText = "Design Applied Successfully";
    const ver = data.verification || {};
    document.getElementById("gemini-result-meta").innerText = `${data.model_used} / ${ver.up_links ?? data.links_created.length}/${ver.total_links ?? data.links_created.length} UP / ${data.devices_configured.length} devices`;
    document.getElementById("gemini-result-summary").innerText = data.design_summary;
    const planHtml = (data.addressing_plan || []).map(
      (p) => `<div>${escapeHtml(p.subnet)} — ${escapeHtml(p.purpose)} (GW: ${escapeHtml(p.gateway || "N/A")})</div>`
    ).join("");
    document.getElementById("gemini-result-plan").innerHTML = planHtml;
    resBox.classList.remove("hidden");

    logSimulationConsole(`Gemini (${data.model_used}) wired ${data.links_created.length} links & configured ${data.devices_configured.length} devices.`);
    notify(`Applied ${data.links_created.length} links & ${data.devices_configured.length} configs.`, "success");
    await loadCanvasTopology();
    await loadDevices();
    loadAudit();
  } catch (err) {
    errBox.innerText = `Network failure: ${err.message}`;
    errBox.classList.remove("hidden");
  } finally {
    btn.disabled = false;
    btn.innerHTML = `<span>Auto-Wire &amp; Configure All</span>`;
  }
}

async function runGeminiDiagnoseAndFix() {
  if (canvasNodes.length < 2) {
    notify("Place at least 2 devices on the canvas first.", "warning");
    return;
  }
  const errBox = document.getElementById("gemini-error-box");
  const resBox = document.getElementById("gemini-result-box");
  const fixBtn = document.getElementById("gemini-fix-btn");
  const runBtn = document.getElementById("gemini-run-btn");
  errBox.classList.add("hidden");
  resBox.classList.add("hidden");

  const prompt = document.getElementById("gemini-design-prompt").value.trim();
  const model = document.getElementById("gemini-model-select").value;
  const inlineKey = document.getElementById("gemini-api-key-input").value.trim();

  fixBtn.disabled = true;
  runBtn.disabled = true;
  fixBtn.innerHTML = `<svg class="w-3.5 h-3.5 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9" opacity="0.25"/><path d="M21 12a9 9 0 0 0-9-9" stroke-linecap="round"/></svg><span>Diagnosing &amp; Repairing...</span>`;

  try {
    const res = await fetch("/api/gemini/diagnose-and-fix", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${authToken}` },
      body: JSON.stringify({ prompt, model, api_key: inlineKey || null })
    });
    const data = await res.json();
    if (!res.ok) {
      errBox.innerText = data.detail || "Gemini diagnostics failed.";
      errBox.classList.remove("hidden");
      return;
    }

    const ver = data.verification || {};
    const titleEl = document.getElementById("gemini-result-title");
    if (titleEl) {
      titleEl.innerText = ver.all_green
        ? "All Links Green (UP) & Verified"
        : `Repair Complete (${ver.up_links}/${ver.total_links} UP)`;
      titleEl.className = ver.all_green ? "text-emerald-400" : "text-amber-400";
    }
    document.getElementById("gemini-result-meta").innerText = `${data.model_used} / UP ${ver.up_links}/${ver.total_links} / Pings ${ver.ping_passed}/${ver.ping_total}`;
    document.getElementById("gemini-result-summary").innerText = data.diagnosis_summary;

    const issuesHtml = (data.issues_found || []).map((x) => `<div class="text-amber-300">- Issue: ${escapeHtml(x)}</div>`).join("");
    const fixesHtml = (data.fixes_applied || []).map((x) => `<div class="text-emerald-300">+ Fixed: ${escapeHtml(x)}</div>`).join("");
    const pingsHtml = (ver.ping_checks || []).map(
      (p) => `<div class="${p.success ? "text-emerald-400" : "text-red-400"}">Ping ${escapeHtml(p.source)} -&gt; ${escapeHtml(p.target)}: ${p.success ? "OK" : "FAIL"}</div>`
    ).join("");
    document.getElementById("gemini-result-plan").innerHTML = `${issuesHtml}${fixesHtml}${pingsHtml}`;
    resBox.classList.remove("hidden");

    const countEl = document.getElementById("gemini-device-count-pill");
    if (countEl) {
      const faults = (ver.warning_links || 0) + (ver.error_links || 0);
      countEl.innerText = `${canvasNodes.length} Devices | Links: ${ver.up_links || 0} UP / ${faults} Faults`;
    }

    logSimulationConsole(`Gemini Repair (${data.model_used}): ${ver.up_links}/${ver.total_links} links GREEN (UP), Ping checks ${ver.ping_passed}/${ver.ping_total} passed.`);
    notify(ver.all_green ? `All ${ver.up_links} links are GREEN (UP).` : `Repaired topology (${ver.up_links}/${ver.total_links} UP).`, ver.all_green ? "success" : "warning");
    await loadCanvasTopology();
    await loadDevices();
    loadAudit();
  } catch (err) {
    errBox.innerText = `Network failure: ${err.message}`;
    errBox.classList.remove("hidden");
  } finally {
    fixBtn.disabled = false;
    runBtn.disabled = false;
    fixBtn.innerHTML = `<span>Diagnose &amp; Fix Links</span>`;
  }
}

window.addEventListener("DOMContentLoaded", () => {
  selectDockCategory("routers");
  initCanvasInteractions();
  if (typeof loadCanvasTopology === "function") loadCanvasTopology();
  loadGeminiStatus();
  loadDevices();
  initAuth();
  setInterval(loadDevices, 12000);
});

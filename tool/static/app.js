/* FallibleUser tool front-end (vanilla JS) */

const API = "";
const WEIGHT_SUM_EPS = 1e-5;
const LS_FALLIBLE_PRESETS = "fallible_custom_presets";
const DEFAULT_SEED = 42;
let runDefaultExp = "dfs_init_ctx_gate";
let activeRunJobId = null;

function getLs(k, d) {
  try {
    const v = localStorage.getItem(k);
    return v != null ? v : d;
  } catch {
    return d;
  }
}
function setLs(k, v) {
  try {
    localStorage.setItem(k, v);
  } catch { /* empty */ }
}

function applyTheme() {
  const a = getLs("appearance", "system");
  const root = document.documentElement;
  if (a === "dark") {
    root.setAttribute("data-theme", "dark");
  } else if (a === "light") {
    root.removeAttribute("data-theme");
  } else {
    const d = window.matchMedia("(prefers-color-scheme: dark)").matches;
    if (d) root.setAttribute("data-theme", "dark");
    else root.removeAttribute("data-theme");
  }
}

function loadFormFromStorage() {
  const keys = [
    ["f_apikey", "api_key"],
    ["f_baseurl", "base_url"],
    ["f_model", "model"],
    ["f_judge", "judge_model"],
    ["f_user", "user_model"],
  ];
  keys.forEach(([id, k]) => {
    const el = document.getElementById(id);
    if (!el) return;
    const v = getLs(k, "");
    if (v) el.value = v;
  });
  const sa = document.getElementById("set_appearance");
  const sl = document.getElementById("set_lang");
  if (sa) sa.value = getLs("appearance", "system");
  if (sl) sl.value = getLs("lang", "en");
  document.documentElement.lang = getLs("lang", "en") === "zh" ? "zh-CN" : "en";
}

function saveFormToStorage() {
  [
    ["api_key", "f_apikey"],
    ["base_url", "f_baseurl"],
    ["model", "f_model"],
    ["judge_model", "f_judge"],
    ["user_model", "f_user"],
  ].forEach(([k, id]) => {
    const el = document.getElementById(id);
    if (el) setLs(k, el.value);
  });
}

/* Navigation */
document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    const p = btn.getAttribute("data-panel");
    document.querySelectorAll(".panel").forEach((x) => x.classList.remove("active"));
    const panel = document.getElementById(`panel-${p}`);
    if (panel) panel.classList.add("active");
  });
});

/* Defaults + presets */
const NEW_CUSTOM = "__new_custom__";
const BUILTIN_LEVELS = ["low", "medium", "high"];

let unclearPresets = null;
let levelBeforeNewCustom = "medium";

function presetNameReserved(name) {
  const n = (name || "").trim();
  if (!n) return false;
  if (n === NEW_CUSTOM) return true;
  return BUILTIN_LEVELS.includes(n.toLowerCase());
}

async function loadDefaults() {
  const r = await fetch(`${API}/api/defaults`);
  const d = await r.json();
  unclearPresets = d.unclear_presets;
  runDefaultExp = d.exp || "dfs_init_ctx_gate";
  if (!getLs("base_url", "")) {
    const u = document.getElementById("f_baseurl");
    if (u && !u.value) u.value = d.base_url || "";
  }
  if (!getLs("model", "")) {
    const m = document.getElementById("f_model");
    if (m && !m.value) m.value = d.model || "";
  }
  const seedEl = document.getElementById("f_seed");
  if (seedEl && (seedEl.value == null || String(seedEl.value).trim() === "")) {
    seedEl.value = d.seed != null ? String(d.seed) : String(DEFAULT_SEED);
  }
  const want = d.unclear_error_level && BUILTIN_LEVELS.includes(d.unclear_error_level)
    ? d.unclear_error_level
    : "medium";
  rebuildUnclearLevelOptions(want);
  syncFallibleCustomUi();
  updatePresetHint();
}

function getCustomPresets() {
  try {
    const a = JSON.parse(getLs(LS_FALLIBLE_PRESETS, "[]"));
    return Array.isArray(a) ? a : [];
  } catch {
    return [];
  }
}

function setCustomPresets(list) {
  setLs(LS_FALLIBLE_PRESETS, JSON.stringify(list));
}

function rebuildUnclearLevelOptions(selectValue) {
  const sel = document.getElementById("f_unclear_lvl");
  if (!sel) return;
  const prev = selectValue != null ? selectValue : sel.value;
  sel.innerHTML = "";
  BUILTIN_LEVELS.forEach((v) => {
    const o = document.createElement("option");
    o.value = v;
    o.textContent = v;
    sel.appendChild(o);
  });
  getCustomPresets().forEach((p) => {
    if (!p || !p.name) return;
    const o = document.createElement("option");
    o.value = p.name;
    o.textContent = p.name;
    sel.appendChild(o);
  });
  const oNew = document.createElement("option");
  oNew.value = NEW_CUSTOM;
  oNew.textContent = t("newCustom");
  sel.appendChild(oNew);

  const pick = prev && [...sel.options].some((x) => x.value === prev) ? prev : "medium";
  sel.value = pick;
  sel.dataset._prevValue = pick;
}

function syncFallibleCustomUi() {
  const sel = document.getElementById("f_unclear_lvl");
  const box = document.getElementById("fallibleCustom");
  const delRow = document.getElementById("fallibleDeleteRow");
  if (!sel || !box) return;
  const v = sel.value;
  if (v === NEW_CUSTOM) {
    box.classList.remove("hidden");
    if (delRow) delRow.classList.add("hidden");
    return;
  }
  box.classList.add("hidden");
  const isSaved = getCustomPresets().some((p) => p && p.name === v);
  if (delRow) delRow.classList.toggle("hidden", !isSaved);
}

function updatePresetHint() {
  const lvl = document.getElementById("f_unclear_lvl")?.value;
  const ph = document.getElementById("presetHint");
  if (!ph) return;
  if (lvl === NEW_CUSTOM) {
    ph.textContent = "";
    return;
  }
  const cp = getCustomPresets().find((p) => p && p.name === lvl);
  if (cp) {
    const pstr = cp.p_trigger != null ? String(cp.p_trigger) : "—";
    const w = [cp.w_slot, cp.w_spec, cp.w_ref].join(", ");
    ph.textContent = t("customPresetHintFmt").replace("{p}", pstr).replace("{w}", w);
    return;
  }
  if (!unclearPresets || !unclearPresets[lvl]) {
    ph.textContent = "";
    return;
  }
  const p = unclearPresets[lvl];
  ph.textContent = `p_trigger=${p.p_trigger}  weights=[${(p.weights || []).join(", ")}]`;
}

function onUnclearLevelChange() {
  syncFallibleCustomUi();
  updatePresetHint();
}

document.getElementById("f_unclear_lvl")?.addEventListener("change", (ev) => {
  const sel = ev.target;
  const oldVal = sel.dataset._prevValue || "medium";
  if (sel.value === NEW_CUSTOM) {
    levelBeforeNewCustom = oldVal !== NEW_CUSTOM ? oldVal : "medium";
  }
  sel.dataset._prevValue = sel.value;
  onUnclearLevelChange();
});

document.getElementById("btnSaveCustomPreset")?.addEventListener("click", () => {
  const errEl = document.getElementById("fallibleErr");
  if (errEl) errEl.textContent = "";
  const a = parseFloat(document.getElementById("f_ws").value);
  const b = parseFloat(document.getElementById("f_wsp").value);
  const c = parseFloat(document.getElementById("f_wr").value);
  if (Number.isNaN(a) || Number.isNaN(b) || Number.isNaN(c) || Math.abs(a + b + c - 1) > WEIGHT_SUM_EPS) {
    if (errEl) errEl.textContent = t("weightSumError");
    return;
  }
  const nameIn = (document.getElementById("f_custom_preset_name").value || "").trim();
  const name = nameIn || t("customPresetUnnamed");
  if (presetNameReserved(name)) {
    if (errEl) errEl.textContent = t("presetNameReserved");
    return;
  }
  const p = (document.getElementById("f_ptrig").value || "").trim();
  let p_trigger = null;
  if (p) {
    const pv = parseFloat(p);
    if (Number.isNaN(pv) || pv < 0 || pv > 1) {
      if (errEl) errEl.textContent = t("pTriggerRange");
      return;
    }
    p_trigger = pv;
  }
  const rec = { name, p_trigger, w_slot: a, w_spec: b, w_ref: c };
  const list = getCustomPresets().filter((x) => !x || x.name !== name);
  list.push(rec);
  setCustomPresets(list);
  rebuildUnclearLevelOptions(name);
  syncFallibleCustomUi();
  updatePresetHint();
});

document.getElementById("btnCancelCustomEdit")?.addEventListener("click", () => {
  const errEl = document.getElementById("fallibleErr");
  if (errEl) errEl.textContent = "";
  rebuildUnclearLevelOptions(levelBeforeNewCustom);
  syncFallibleCustomUi();
  updatePresetHint();
});

document.getElementById("btnDeleteCustomPreset")?.addEventListener("click", () => {
  const sel = document.getElementById("f_unclear_lvl");
  const name = sel && sel.value;
  if (!name || name === NEW_CUSTOM || BUILTIN_LEVELS.includes(name)) return;
  setCustomPresets(getCustomPresets().filter((x) => !x || x.name !== name));
  rebuildUnclearLevelOptions("medium");
  syncFallibleCustomUi();
  updatePresetHint();
  const n = document.getElementById("f_custom_preset_name");
  if (n) n.value = "";
});

function syncSampleCustomInput() {
  const sm = document.getElementById("f_sample_mode")?.value;
  const ci = document.getElementById("f_samplen_custom");
  if (!ci) return;
  ci.classList.toggle("hidden", sm !== "custom");
}

document.getElementById("f_sample_mode")?.addEventListener("change", syncSampleCustomInput);

function getRunModeAndSample() {
  const sm = document.getElementById("f_sample_mode")?.value || "20";
  if (sm === "all") return { mode: "full", sample_n: null };
  if (sm === "custom") {
    const raw = (document.getElementById("f_samplen_custom")?.value || "").trim();
    const n = parseInt(raw, 10);
    if (!Number.isFinite(n) || n < 1) return { error: t("sampleCustomInvalid") };
    return { mode: "sample", sample_n: n };
  }
  const n = parseInt(sm, 10);
  if (!Number.isFinite(n) || n < 1) return { error: t("sampleCustomInvalid") };
  return { mode: "sample", sample_n: n };
}

function parseMaxSteps() {
  const raw = (document.getElementById("f_maxsteps")?.value ?? "").toString().trim();
  if (raw === "") return { ok: true, value: 20 };
  const n = parseInt(raw, 10);
  if (Number.isNaN(n)) return { ok: false };
  return { ok: true, value: n };
}

/* Datasets */
async function loadDatasets(selectPath) {
  const sel = document.getElementById("f_dataset");
  const keep = selectPath != null ? selectPath : sel.value;
  sel.innerHTML = "";
  const r = await fetch(`${API}/api/datasets`);
  const d = await r.json();
  (d.datasets || []).forEach((x) => {
    const o = document.createElement("option");
    o.value = x.path;
    o.textContent = x.name;
    sel.appendChild(o);
  });
  if (keep && [...sel.options].some((o) => o.value === keep)) sel.value = keep;
}

document.getElementById("btnUploadDataset")?.addEventListener("click", async () => {
  const inp = document.getElementById("f_dataset_file");
  const errEl = document.getElementById("datasetErr");
  if (errEl) errEl.textContent = "";
  if (!inp || !inp.files || !inp.files[0]) {
    if (errEl) errEl.textContent = t("uploadFail");
    return;
  }
  const fd = new FormData();
  fd.append("file", inp.files[0]);
  let r;
  let j;
  try {
    r = await fetch(`${API}/api/datasets/upload`, { method: "POST", body: fd });
    j = await r.json();
  } catch (e) {
    if (errEl) errEl.textContent = t("runNetworkError");
    return;
  }
  if (!r.ok || !j.ok) {
    if (errEl) errEl.textContent = j.error || t("uploadFail");
    return;
  }
  inp.value = "";
  await loadDatasets(j.dataset.path);
});

/* Test API */
document.getElementById("btnTestApi")?.addEventListener("click", async () => {
  saveFormToStorage();
  const out = document.getElementById("testApiResult");
  out.textContent = t("testing");
  const body = {
    api_key: document.getElementById("f_apikey").value,
    base_url: document.getElementById("f_baseurl").value,
    model: document.getElementById("f_model").value,
  };
  const r = await fetch(`${API}/api/test-api`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const j = await r.json();
  out.textContent = j.ok ? `${j.message}: ${(j.response || "").slice(0, 60)}` : (j.error || "fail");
});

/* Run job */
let runTimer = null;

function setRunJobUiIdle() {
  activeRunJobId = null;
  const start = document.getElementById("btnStartRun");
  const stop = document.getElementById("btnStopRun");
  if (start) start.disabled = false;
  if (stop) stop.disabled = true;
}

function setRunJobUiActive(jid) {
  activeRunJobId = jid;
  const start = document.getElementById("btnStartRun");
  const stop = document.getElementById("btnStopRun");
  if (start) start.disabled = true;
  if (stop) stop.disabled = false;
}

function parseSeedValue() {
  const raw = (document.getElementById("f_seed") && document.getElementById("f_seed").value) || "";
  const s = String(raw).trim();
  if (s === "") return DEFAULT_SEED;
  const n = parseInt(s, 10);
  return Number.isNaN(n) ? DEFAULT_SEED : n;
}

document.getElementById("btnStartRun")?.addEventListener("click", async () => {
  saveFormToStorage();
  const errEl = document.getElementById("fallibleErr");
  if (errEl) errEl.textContent = "";
  const st = document.getElementById("runJobStatus");
  const bStart = document.getElementById("btnStartRun");
  if (bStart) bStart.disabled = true;
  if (st) st.textContent = t("starting");

  const lvl = document.getElementById("f_unclear_lvl").value;
  let unclearErrorLevel = "medium";
  let unclearWeights = null;
  let unclearPtr = null;
  let unclearCustomPresetName = null;

  if (lvl === NEW_CUSTOM) {
    if (errEl) errEl.textContent = t("finishCustomFirst");
    setRunJobUiIdle();
    if (st) st.textContent = "—";
    return;
  }
  if (BUILTIN_LEVELS.includes(lvl)) {
    unclearErrorLevel = lvl;
  } else {
    const preset = getCustomPresets().find((x) => x && x.name === lvl);
    if (!preset) {
      if (errEl) errEl.textContent = t("presetNotFound");
      setRunJobUiIdle();
      if (st) st.textContent = "—";
      return;
    }
    unclearErrorLevel = "medium";
    unclearWeights = [preset.w_slot, preset.w_spec, preset.w_ref];
    if (preset.p_trigger != null) unclearPtr = preset.p_trigger;
    unclearCustomPresetName = preset.name;
  }

  const ms = parseMaxSteps();
  if (!ms.ok) {
    if (errEl) errEl.textContent = t("maxStepsInvalid");
    setRunJobUiIdle();
    if (st) st.textContent = "—";
    return;
  }

  const modeSample = getRunModeAndSample();
  if (modeSample.error) {
    if (errEl) errEl.textContent = modeSample.error;
    setRunJobUiIdle();
    if (st) st.textContent = "—";
    return;
  }

  const maxTokRaw = (document.getElementById("f_maxtok").value || "").trim();
  let maxTokens = 1024;
  if (maxTokRaw !== "") {
    maxTokens = parseInt(maxTokRaw, 10);
    if (Number.isNaN(maxTokens)) {
      if (errEl) errEl.textContent = "max_tokens invalid";
      setRunJobUiIdle();
      if (st) st.textContent = "—";
      return;
    }
  }

  const toRaw = (document.getElementById("f_timeout").value || "").trim();
  let timeoutSec = 120;
  if (toRaw !== "") {
    const tf = parseFloat(toRaw);
    if (Number.isNaN(tf)) {
      if (errEl) errEl.textContent = "timeout invalid";
      setRunJobUiIdle();
      if (st) st.textContent = "—";
      return;
    }
    timeoutSec = tf;
  }

  const body = {
    api_key: document.getElementById("f_apikey").value,
    base_url: document.getElementById("f_baseurl").value,
    model: document.getElementById("f_model").value,
    judge_model: document.getElementById("f_judge").value || document.getElementById("f_model").value,
    user_model: document.getElementById("f_user").value || document.getElementById("f_model").value,
    mode: modeSample.mode,
    exp: runDefaultExp,
    data_path: document.getElementById("f_dataset").value,
    sample_n: modeSample.sample_n,
    max_steps: ms.value,
    temperature: parseFloat(document.getElementById("f_temp").value),
    judge_temperature: parseFloat(document.getElementById("f_jtemp").value),
    user_temperature: parseFloat(document.getElementById("f_utemp").value),
    max_tokens: maxTokens,
    timeout: timeoutSec,
    seed: parseSeedValue(),
    verbose: true,
    unclear_injection_enabled: document.getElementById("f_unclear_on").checked,
    unclear_error_level: unclearErrorLevel,
    unclear_p_trigger: unclearPtr,
    unclear_weights: unclearWeights,
  };
  if (unclearCustomPresetName) body.unclear_custom_preset_name = unclearCustomPresetName;

  let r;
  let j;
  try {
    r = await fetch(`${API}/api/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    j = await r.json();
  } catch (e) {
    document.getElementById("runJobId").textContent = "—";
    if (st) st.textContent = t("runNetworkError");
    setRunJobUiIdle();
    return;
  }
  if (r.status >= 400) {
    document.getElementById("runJobId").textContent = "—";
    if (st) st.textContent = j.error || String(r.status);
    setRunJobUiIdle();
    return;
  }
  const jid = j.job_id;
  document.getElementById("runJobId").textContent = jid;
  if (st) st.textContent = "pending";
  setRunJobUiActive(jid);
  if (runTimer) clearInterval(runTimer);
  runTimer = setInterval(() => pollJob(jid), 1000);
  pollJob(jid);
});

document.getElementById("btnStopRun")?.addEventListener("click", async () => {
  if (!activeRunJobId) return;
  try {
    const r = await fetch(`${API}/api/run/${activeRunJobId}/stop`, { method: "POST" });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) {
      const stStop = document.getElementById("runJobStatus");
      if (stStop) stStop.textContent = j.error || t("stopFailed");
    }
  } catch (e) {
    const stStop = document.getElementById("runJobStatus");
    if (stStop) stStop.textContent = t("runNetworkError");
  }
  pollJob(activeRunJobId);
});

async function pollJob(jid) {
  let s;
  let l;
  try {
    [s, l] = await Promise.all([
      fetch(`${API}/api/run/${jid}`).then((x) => x.json()),
      fetch(`${API}/api/run/${jid}/logs`).then((x) => x.json()),
    ]);
  } catch (e) {
    const stPoll = document.getElementById("runJobStatus");
    if (stPoll) stPoll.textContent = t("runNetworkError");
    return;
  }
  document.getElementById("runJobStatus").textContent = s.status;
  document.getElementById("runLogs").textContent = l.logs || "";
  const done = s.status === "completed" || s.status === "failed" || s.status === "cancelled";
  if (done) {
    if (runTimer) {
      clearInterval(runTimer);
      runTimer = null;
    }
    setRunJobUiIdle();
    if (s.status === "completed" && s.metrics_path) {
      loadMetricsByPath(s.metrics_path);
      if (s.conversation_path) loadConvByPath(s.conversation_path);
      document.querySelectorAll(".panel").forEach((x) => x.classList.remove("active"));
      document.getElementById("panel-metrics").classList.add("active");
      document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
      const nb = document.querySelector('.nav-btn[data-panel="metrics"]');
      if (nb) nb.classList.add("active");
    }
  }
}

/* Metrics */
async function loadMetricsList() {
  const r = await fetch(`${API}/api/results`);
  const d = await r.json();
  const sel = document.getElementById("selMetrics");
  sel.innerHTML = "";
  (d.metrics || []).forEach((x) => {
    const o = document.createElement("option");
    o.value = x.path;
    o.textContent = x.name;
    sel.appendChild(o);
  });
}

function renderMetricsSummary(sm) {
  const el = document.getElementById("metricsBody");
  const oa = {
    total_test_samples: sm.total_test_samples,
    total_hidden_requirements: sm.total_hidden_requirements,
    total_elicited: sm.total_elicited,
    average_elicitation_ratio: sm.average_elicitation_ratio,
    average_tkqr: sm.average_tkqr,
    average_ora: sm.average_ora,
    elicitation_ratio_from_totals: sm.elicitation_ratio_from_totals,
  };
  let h = "<h3>Summary</h3><ul>";
  Object.keys(oa).forEach((k) => { h += `<li><code>${k}</code>: ${oa[k]}</li>`; });
  h += "</ul>";

  function tbl(title, rows, cols) {
    h += `<h3>${title}</h3><div class="table-wrap"><table class="data"><thead><tr>`;
    cols.forEach((c) => { h += `<th>${c}</th>`; });
    h += "</tr></thead><tbody>";
    rows.forEach((row) => {
      h += "<tr>";
      row.forEach((cell) => { h += `<td>${cell}</td>`; });
      h += "</tr>";
    });
    h += "</tbody></table></div>";
  }

  const ate = sm.action_type_effectiveness || {};
  const ateRows = Object.keys(ate).map((k) => {
    const v = ate[k] || {};
    return [k, v.total, v.effective, (v.effectiveness_ratio != null ? v.effectiveness_ratio.toFixed(3) : "")];
  });
  if (ateRows.length) tbl("action_type_effectiveness", ateRows, ["action_type", "total", "effective", "effectiveness_ratio"]);

  const aspe = sm.aspect_type_elicitation || {};
  const aspRows = Object.keys(aspe).map((k) => {
    const v = aspe[k] || {};
    return [k, v.total, v.elicited, (v.elicitation_ratio != null ? v.elicitation_ratio.toFixed(3) : "")];
  });
  if (aspRows.length) tbl("aspect_type_elicitation", aspRows, ["aspect", "total", "elicited", "elicitation_ratio"]);

  const apps = sm.application_type_statistics || {};
  const appRows = Object.keys(apps).map((k) => {
    const v = apps[k] || {};
    return [k, v.num_tasks, v.average_elicitation_ratio, v.average_tkqr, v.average_ora];
  });
  if (appRows.length) {
    tbl("application_type_statistics", appRows, [
      "application_type", "num_tasks", "avg_elicitation", "avg_tkqr", "avg_ora",
    ]);
  }

  const tr = sm.task_results || [];
  if (tr.length) {
    h += "<h3>task_results</h3><div class=\"table-wrap\"><table class=\"data\"><thead><tr>";
    ["task_id", "total_requirements", "total_elicited", "elicitation_ratio", "tkqr", "ora", "num_rounds"].forEach((c) => { h += `<th>${c}</th>`; });
    h += "</tr></thead><tbody>";
    tr.forEach((r) => {
      h += "<tr>";
      [r.task_id, r.total_requirements, r.total_elicited, r.elicitation_ratio, r.tkqr, r.ora, r.num_rounds].forEach((c) => {
        h += `<td>${c}</td>`;
      });
      h += "</tr>";
    });
    h += "</tbody></table></div>";
  }

  el.innerHTML = h;
}

async function loadMetricsByPath(p) {
  const url = p ? `${API}/api/metrics?path=${encodeURIComponent(p)}` : `${API}/api/metrics`;
  const r = await fetch(url);
  if (!r.ok) {
    document.getElementById("metricsBody").textContent = await r.text();
    return;
  }
  const d = await r.json();
  if (d.error) {
    document.getElementById("metricsBody").textContent = d.error;
    return;
  }
  renderMetricsSummary(d.summary || {});
}

document.getElementById("btnLoadMetrics")?.addEventListener("click", async () => {
  await loadMetricsList();
  const path = document.getElementById("selMetrics").value;
  await loadMetricsByPath(path);
});
document.getElementById("selMetrics")?.addEventListener("change", (e) => {
  loadMetricsByPath(e.target.value);
});

/* Conversation */
let convData = { tasks: [], path: "" };

async function loadConvList() {
  const r = await fetch(`${API}/api/results`);
  const d = await r.json();
  const sel = document.getElementById("selConvFile");
  sel.innerHTML = "";
  (d.conversations || []).forEach((x) => {
    const o = document.createElement("option");
    o.value = x.path;
    o.textContent = x.name;
    sel.appendChild(o);
  });
}

function turnClass(turn) {
  const inj = turn.unclear_injected;
  const pf = turn.unclear_parse_failed;
  const hit = turn.is_hit;
  if (pf) return "bad";
  if (inj) return "unclear";
  if (hit) return "hit";
  return "nohit";
}

function renderConv() {
  const taskIdx = parseInt(document.getElementById("selTask").value, 10) || 0;
  const task = convData.tasks[taskIdx];
  const box = document.getElementById("convBody");
  if (!task) {
    box.innerHTML = `<p class="muted">${t("empty")}</p>`;
    return;
  }
  let h = `<p class="hint">${task.initial_requirements || ""}</p>`;
  h += "<h3>user_stories</h3><ul>";
  (task.user_stories || []).forEach((s) => { h += `<li>${esc(s)}</li>`; });
  h += "</ul>";
  (task.conversation || []).forEach((turn) => {
    const c = turnClass(turn);
    h += `<div class="turn-card ${c}">`;
    h += `<strong>turn ${turn.turn}</strong> is_hit=${turn.is_hit} unclear=${turn.unclear_injected || false}<br/>`;
    h += `<div class="turn-msg turn-msg--interviewer"><div class="turn-msg__label muted">interviewer</div><p>${esc(turn.interviewer || "")}</p></div>`;
    h += `<div class="turn-msg turn-msg--user"><div class="turn-msg__label muted">user</div><p>${esc(turn.user || "")}</p></div>`;
    h += "<table class=\"data\"><tr>";
    h += `<td>action</td><td>${esc(turn.action_type)} / pre: ${esc(turn.pre_action_type)} / qa: ${esc(turn.qa_action_type)}</td></tr>`;
    h += `<tr><td>elicited</td><td>${esc(JSON.stringify(turn.elicited_requirement_ids))}</td></tr>`;
    h += `<tr><td>question_targets</td><td>${turn.question_targets_requirement}</td></tr>`;
    h += `<tr><td>relevant_to_url</td><td>${turn.is_relevant_to_url}</td></tr>`;
    h += "</table>";
    h += detailsJson("pre_judgement", turn.pre_judgement);
    h += detailsJson("qa_judgement", turn.qa_judgement);
    h += detailsJson("hit_details", turn.hit_details);
    h += detailsJson("unclear_injection", turn.unclear_injection);
    h += `<div class="muted">user_response_clear / final</div><p>${esc(turn.user_response_clear || "")}</p><p>${esc(turn.user_response_final || "")}</p>`;
    h += "</div>";
  });
  box.innerHTML = h;
}

function detailsJson(name, obj) {
  const s = JSON.stringify(obj, null, 2);
  return `<details class="json-fold"><summary>${name}</summary><pre>${esc(s)}</pre></details>`;
}

function esc(s) {
  const d = document.createElement("div");
  d.textContent = s;
  return d.innerHTML;
}

async function loadConvByPath(p) {
  const url = p ? `${API}/api/conversation?path=${encodeURIComponent(p)}` : `${API}/api/conversation`;
  const r = await fetch(url);
  const d = await r.json();
  if (d.error) {
    document.getElementById("convBody").textContent = d.error;
    return;
  }
  convData.tasks = d.tasks || [];
  const st = document.getElementById("selTask");
  st.innerHTML = "";
  convData.tasks.forEach((t, i) => {
    const o = document.createElement("option");
    o.value = String(i);
    o.textContent = t.task_id || `task ${i}`;
    st.appendChild(o);
  });
  renderConv();
}

document.getElementById("btnLoadConv")?.addEventListener("click", async () => {
  await loadConvList();
  loadConvByPath(document.getElementById("selConvFile").value);
});
document.getElementById("selTask")?.addEventListener("change", renderConv);
document.getElementById("selConvFile")?.addEventListener("change", (e) => {
  loadConvByPath(e.target.value);
});

/* Settings modal */
const modal = document.getElementById("modalSettings");
document.getElementById("openSettings")?.addEventListener("click", () => {
  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");
});
function closeSettings() {
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
}
document.getElementById("btnCloseSettings")?.addEventListener("click", closeSettings);
document.getElementById("btnSaveSettings")?.addEventListener("click", () => {
  setLs("appearance", document.getElementById("set_appearance").value);
  setLs("lang", document.getElementById("set_lang").value);
  document.documentElement.lang = getLs("lang", "en") === "zh" ? "zh-CN" : "en";
  applyTheme();
  applyI18n(document.body);
  const ulv = document.getElementById("f_unclear_lvl")?.value;
  if (ulv) {
    rebuildUnclearLevelOptions(ulv);
    syncFallibleCustomUi();
    updatePresetHint();
  }
  syncSampleCustomInput();
  closeSettings();
});

/* Init */
async function init() {
  applyTheme();
  loadFormFromStorage();
  applyI18n(document.body);
  await loadDefaults();
  applyI18n(document.body);
  syncSampleCustomInput();
  await loadDatasets();
  await loadMetricsList();
  await loadConvList();
  if (matchMedia) {
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
      if (getLs("appearance", "system") === "system") applyTheme();
    });
  }
  try {
    await loadMetricsByPath();
  } catch (e) {
    console.warn(e);
  }
  const ta = document.getElementById("testApiResult");
  if (ta) ta.textContent = "";
}
init().catch((e) => { console.error(e); });

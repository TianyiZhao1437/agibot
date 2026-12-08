"use strict";

// ---------- config ----------

const WINDOW_S = 30; // chart history window (robot time)
const SERIES_VARS = ["--s1", "--s2", "--s3", "--s4", "--s5", "--s6", "--s7", "--s8"];

// Joint arrays are split per body part. Left arm first, then right (GDK convention).
const JOINT_GROUPS = [
  { id: "head", title: "Head", prefix: "H", from: 0, to: 3,
    pos: "head_joint_states", vel: "head_velocity", eff: "head_effort", mode: "head_mode" },
  { id: "waist", title: "Waist", prefix: "W", from: 0, to: 5,
    pos: "waist_joint_states", vel: "waist_velocity", eff: "waist_effort", mode: "waist_mode" },
  { id: "arm_l", title: "Left arm", prefix: "L", from: 0, to: 7,
    pos: "arm_joint_states", vel: "arm_velocity", eff: "arm_effort", mode: "arm_mode" },
  { id: "arm_r", title: "Right arm", prefix: "R", from: 7, to: 14,
    pos: "arm_joint_states", vel: "arm_velocity", eff: "arm_effort", mode: "arm_mode" },
];

// ---------- helpers ----------

const $ = (id) => document.getElementById(id);

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else node.setAttribute(k, v);
  }
  node.append(...children);
  return node;
}

function fmt(v, digits = 3) {
  if (typeof v === "number") return Number.isInteger(v) ? String(v) : v.toFixed(digits);
  if (v === null || v === undefined) return "–";
  return String(v);
}

const isNumArray = (v) => Array.isArray(v) && v.length > 0 && v.every((x) => typeof x === "number");
const slice = (arr, from, to) => (Array.isArray(arr) ? arr.slice(from, to) : []);

function quatToRpyDeg(q) {
  if (!isNumArray(q) || q.length !== 4) return [null, null, null];
  const [x, y, z, w] = q;
  const roll = Math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y));
  const sinp = Math.max(-1, Math.min(1, 2 * (w * y - z * x)));
  const pitch = Math.asin(sinp);
  const yaw = Math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z));
  const d = 180 / Math.PI;
  return [roll * d, pitch * d, yaw * d];
}

// ---------- history + charts ----------

class History {
  constructor(windowS) { this.windowS = windowS; this.series = new Map(); }

  push(key, t, values) {
    let s = this.series.get(key);
    if (!s) { s = { t: [], v: [] }; this.series.set(key, s); }
    if (s.t.length && t <= s.t[s.t.length - 1]) return; // same frame served twice
    s.t.push(t); s.v.push(values);
    const cut = t - this.windowS;
    let i = 0;
    while (i < s.t.length && s.t[i] < cut) i++;
    if (i) { s.t.splice(0, i); s.v.splice(0, i); }
  }

  get(key) { return this.series.get(key); }
}

const history = new History(WINDOW_S);

class Chart {
  constructor(key, labels, { legend = true, cls = "chart" } = {}) {
    this.key = key;
    this.canvas = el("canvas", { class: cls });
    this.root = el("div", { class: "chart-wrap" }, this.canvas);
    if (legend && labels.length) {
      const lg = el("div", { class: "legend" });
      labels.forEach((label, i) => {
        const swatch = el("i");
        swatch.style.background = `var(${SERIES_VARS[i % SERIES_VARS.length]})`;
        lg.append(el("span", {}, swatch, label));
      });
      this.root.append(lg);
    }
  }

  draw(colors, tNow) {
    const c = this.canvas;
    if (!c.isConnected || c.offsetParent === null) return; // hidden
    const dpr = window.devicePixelRatio || 1;
    const w = c.clientWidth, h = c.clientHeight;
    if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) {
      c.width = Math.round(w * dpr); c.height = Math.round(h * dpr);
    }
    const ctx = c.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    const s = history.get(this.key);
    if (!s || !s.t.length) return;
    let lo = Infinity, hi = -Infinity;
    for (const vals of s.v) for (const v of vals) if (typeof v === "number") { lo = Math.min(lo, v); hi = Math.max(hi, v); }
    if (!isFinite(lo)) return;
    if (hi - lo < 1e-6) { lo -= 0.5; hi += 0.5; }
    const pad = (hi - lo) * 0.08; lo -= pad; hi += pad;

    const left = 44, right = 4, top = 4, bottom = 4;
    const pw = w - left - right, ph = h - top - bottom;
    const x = (t) => left + ((t - (tNow - WINDOW_S)) / WINDOW_S) * pw;
    const y = (v) => top + (1 - (v - lo) / (hi - lo)) * ph;

    ctx.strokeStyle = colors.grid; ctx.lineWidth = 1;
    ctx.fillStyle = colors.muted; ctx.font = "10px system-ui, sans-serif"; ctx.textAlign = "right";
    for (const f of [0, 0.5, 1]) {
      const v = lo + (hi - lo) * f, yy = y(v);
      ctx.beginPath(); ctx.moveTo(left, yy); ctx.lineTo(w - right, yy); ctx.stroke();
      ctx.fillText(fmtAxis(Math.abs(v) < (hi - lo) * 1e-3 ? 0 : v), left - 4, Math.min(h - 2, Math.max(10, yy + 3)));
    }

    const n = s.v[s.v.length - 1].length;
    ctx.lineWidth = 1.5;
    for (let j = 0; j < n; j++) {
      ctx.strokeStyle = colors.series[j % colors.series.length];
      ctx.beginPath();
      let started = false;
      for (let i = 0; i < s.t.length; i++) {
        const v = s.v[i][j];
        if (typeof v !== "number") { started = false; continue; }
        const xx = x(s.t[i]), yy = y(v);
        if (started) ctx.lineTo(xx, yy); else { ctx.moveTo(xx, yy); started = true; }
      }
      ctx.stroke();
    }
  }
}

function fmtAxis(v) {
  const a = Math.abs(v);
  if (a === 0) return "0";
  if (a >= 1000 || a < 0.01) return v.toExponential(1);
  return v.toFixed(a >= 10 ? 1 : 2);
}

function readColors() {
  const css = getComputedStyle(document.documentElement);
  return {
    grid: css.getPropertyValue("--grid").trim(),
    muted: css.getPropertyValue("--muted").trim(),
    text: css.getPropertyValue("--text").trim(),
    accent: css.getPropertyValue("--accent").trim(),
    series: SERIES_VARS.map((v) => css.getPropertyValue(v).trim()),
  };
}

const charts = new Map(); // key -> Chart
function chart(key, labels, opts) {
  if (!charts.has(key)) charts.set(key, new Chart(key, labels, opts));
  return charts.get(key);
}

// ---------- state ----------

let latest = null;       // last {status, data}
let renderPending = false;
let imageIntervalMs = 200;

// ---------- header ----------

function renderHeader(status, data) {
  const conn = $("conn");
  // Robot and browser clocks differ, so use the server's own receive age.
  const age = status && status.connected ? status.last_sample_age_s : null;
  if (!status || !status.connected) {
    conn.className = "pill off"; conn.textContent = "disconnected";
    conn.title = status && status.last_error ? status.last_error : "";
  } else if (status.last_sample_age_s !== null && status.last_sample_age_s > 2) {
    conn.className = "pill stale"; conn.textContent = "stale"; conn.title = "";
  } else {
    conn.className = "pill on"; conn.textContent = "live"; conn.title = "";
  }
  if (status) {
    $("robot").textContent = status.robot || "–";
    $("rate").textContent = `${fmt(status.state_hz_measured, 1)} Hz`;
    if (status.image_hz_target > 0) imageIntervalMs = 1000 / status.image_hz_target;
  }
  $("proto").textContent = data ? fmt(data.protocol_version) : "–";
  $("age").textContent = age === null ? "–" : `${(age * 1000).toFixed(0)} ms`;
}

// ---------- alerts ----------

function renderAlerts(s) {
  const box = $("alerts");
  box.replaceChildren();
  const codes = Array.isArray(s.err_code) ? s.err_code : [];
  const msgs = Array.isArray(s.err_msg) ? s.err_msg : [];
  const hasErr = codes.some((c) => c) || msgs.some((m) => m);
  if (hasErr) {
    const a = el("div", { class: "alert" }, el("strong", { text: `err_code: ${codes.join(", ")}` }));
    for (const m of msgs) if (m) a.append(el("pre", { text: m }));
    box.append(a);
  }
  const faults = Array.isArray(s.faults) ? s.faults : [];
  $("fault-count").textContent = `${faults.length} fault(s)`;
  if (faults.length) {
    const table = el("table", { class: "data" });
    table.append(el("tr", {}, ...["Severity", "Component", "Type", "Description", "Code"].map((t) => el("th", { text: t }))));
    for (const f of faults) {
      table.append(el("tr", {},
        el("td", { class: `sev sev-${f.severity}`, text: fmt(f.severity) }),
        el("td", { text: fmt(f.component) }),
        el("td", { text: fmt(f.fault_type) }),
        el("td", { text: fmt(f.description) }),
        el("td", { text: fmt(f.fault_code) })));
    }
    box.append(el("div", { class: "table-scroll" }, table));
  }
  if (!hasErr && !faults.length) box.append(el("p", { class: "muted", text: "No errors or faults." }));
}

// ---------- cameras ----------

const camCards = new Map();

function renderCameras(data) {
  const grid = $("cameras");
  for (const cam of data.cameras || []) {
    let card = camCards.get(cam.name);
    if (!card) {
      const img = el("img", { alt: cam.name });
      const info = el("span");
      const ts = el("span");
      const node = el("div", { class: "card cam" }, el("h3", { text: cam.name }), img,
        el("div", { class: "meta" }, info, ts));
      card = { node, img, info, ts };
      camCards.set(cam.name, card);
      grid.append(node);
      startCameraLoop(cam.name, img);
    }
    card.info.textContent = `${cam.width}×${cam.height} ${cam.encoding}${cam.color_format ? " " + cam.color_format : ""}`;
    // Offset from the state timestamp (same robot clock), 0 means aligned.
    const dt = (cam.timestamp_ns - data.timestamps.states) / 1e6;
    card.ts.textContent = isFinite(dt) ? `Δ vs states ${dt.toFixed(0)} ms` : "";
  }
  if (!camCards.size) grid.replaceChildren(el("p", { class: "muted", text: "No camera images yet." }));
  const missing = data.cameras_unavailable || [];
  $("cams-missing").textContent = missing.length ? `No data: ${missing.join(", ")}` : "";
}

function startCameraLoop(name, img) {
  const next = () => {
    img.src = `/api/camera/${encodeURIComponent(name)}?t=${Date.now()}`;
  };
  img.onload = () => setTimeout(next, imageIntervalMs);
  img.onerror = () => setTimeout(next, 1000);
  next();
}

// ---------- joints ----------

const jointCards = new Map();

function renderJoints(s, t) {
  const grid = $("joints");
  for (const g of JOINT_GROUPS) {
    const pos = slice(s[g.pos], g.from, g.to);
    if (!pos.length) continue;
    const names = pos.map((_, i) => `${g.prefix}${i + 1}`);
    history.push(`joint.${g.id}`, t, pos);
    let card = jointCards.get(g.id);
    if (!card) {
      const table = el("table", { class: "data" });
      table.append(el("tr", {}, ...["Joint", "Pos (rad)", "Vel (rad/s)", "Effort", "Mode"].map((x) => el("th", { text: x }))));
      const rows = names.map((n) => {
        const cells = [0, 1, 2, 3].map(() => el("td"));
        table.append(el("tr", {}, el("td", { text: n }), ...cells));
        return cells;
      });
      const c = chart(`joint.${g.id}`, names);
      const node = el("div", { class: "card" }, el("h3", { text: g.title }), table, c.root);
      card = { rows };
      jointCards.set(g.id, card);
      grid.append(node);
    }
    const vel = slice(s[g.vel], g.from, g.to);
    const eff = slice(s[g.eff], g.from, g.to);
    const mode = slice(s[g.mode], g.from, g.to);
    card.rows.forEach((cells, i) => {
      cells[0].textContent = fmt(pos[i], 4);
      cells[1].textContent = fmt(vel[i], 4);
      cells[2].textContent = fmt(eff[i], 3);
      cells[3].textContent = fmt(mode[i]);
    });
  }

  // grippers / effectors: [left, right]
  const grip = s.gripper_states, effr = s.effector_states;
  if (isNumArray(grip) || isNumArray(effr)) {
    history.push("joint.gripper", t, [...(grip || []), ...(effr || [])]);
    let card = jointCards.get("gripper");
    if (!card) {
      const table = el("table", { class: "data" });
      table.append(el("tr", {}, ...["Side", "Gripper", "Effector"].map((x) => el("th", { text: x }))));
      const rows = ["Left", "Right"].map((side) => {
        const cells = [el("td"), el("td")];
        table.append(el("tr", {}, el("td", { text: side }), ...cells));
        return cells;
      });
      const c = chart("joint.gripper", ["gripper L", "gripper R", "effector L", "effector R"]);
      grid.append(el("div", { class: "card" }, el("h3", { text: "Grippers" }), table, c.root));
      card = { rows };
      jointCards.set("gripper", card);
    }
    card.rows.forEach((cells, i) => {
      cells[0].textContent = fmt((grip || [])[i], 4);
      cells[1].textContent = fmt((effr || [])[i], 4);
    });
  }
}

// ---------- wrench ----------

let wrenchBuilt = false;

function renderWrench(s, t) {
  const frame = (s.end_wrench || {}).base_link;
  if (!frame) return;
  const grid = $("wrench");
  for (const arm of ["left_arm", "right_arm"]) {
    const w = frame[arm];
    if (!w) continue;
    if (isNumArray(w.force)) history.push(`wrench.${arm}.force`, t, w.force);
    if (isNumArray(w.torque)) history.push(`wrench.${arm}.torque`, t, w.torque);
  }
  if (wrenchBuilt) return;
  wrenchBuilt = true;
  for (const arm of ["left_arm", "right_arm"]) {
    const title = arm === "left_arm" ? "Left arm" : "Right arm";
    grid.append(el("div", { class: "card" },
      el("h3", { text: `${title} force (N)` }), chart(`wrench.${arm}.force`, ["Fx", "Fy", "Fz"]).root,
      el("h3", { text: `${title} torque (Nm)` }), chart(`wrench.${arm}.torque`, ["Tx", "Ty", "Tz"]).root));
  }
}

// ---------- poses ----------

function poseEntries(s) {
  const out = [];
  for (const kind of ["end_pose", "tool_pose"]) {
    for (const [frame, arms] of Object.entries(s[kind] || {})) {
      for (const [arm, p] of Object.entries(arms || {})) {
        if (p) out.push([`${kind} ${arm} @ ${frame}`, p.position, p.orientation]);
      }
    }
  }
  if (s.waist_pose) out.push(["waist_pose", s.waist_pose.position, s.waist_pose.orientation]);
  if (s.robot_position) out.push(["robot (base)", s.robot_position, s.robot_orientation]);
  for (const tf of Object.values(s.tf || {})) {
    if (tf) out.push([`tf ${tf.child_frame_id} @ ${tf.frame_id}`, tf.position, tf.orientation]);
  }
  return out;
}

function renderPoses(s) {
  const table = $("poses");
  table.replaceChildren(el("tr", {},
    ...["Name", "x (m)", "y (m)", "z (m)", "roll", "pitch", "yaw"].map((x) => el("th", { text: x }))));
  for (const [name, p, q] of poseEntries(s)) {
    const [r, pi, y] = quatToRpyDeg(q);
    const pos = isNumArray(p) ? p : [];
    table.append(el("tr", {}, el("td", { text: name }),
      ...[pos[0], pos[1], pos[2]].map((v) => el("td", { text: fmt(v, 4) })),
      ...[r, pi, y].map((v) => el("td", { text: fmt(v, 1) }))));
  }
}

// ---------- base trajectory ----------

function renderTrajectory(s, t, colors) {
  const p = s.robot_position;
  if (!isNumArray(p)) return;
  history.push("base.xy", t, [p[0], p[1]]);
  const yaw = quatToRpyDeg(s.robot_orientation)[2];
  $("traj-info").textContent = `x ${fmt(p[0], 3)} m, y ${fmt(p[1], 3)} m, yaw ${fmt(yaw, 1)}°  (last ${WINDOW_S} s)`;

  const c = $("traj");
  const dpr = window.devicePixelRatio || 1;
  const w = c.clientWidth, h = c.clientHeight;
  c.width = Math.round(w * dpr); c.height = Math.round(h * dpr);
  const ctx = c.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  const hs = history.get("base.xy");
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  for (const [x, y] of hs.v) { minX = Math.min(minX, x); maxX = Math.max(maxX, x); minY = Math.min(minY, y); maxY = Math.max(maxY, y); }
  const span = Math.max(maxX - minX, maxY - minY, 1.0) * 1.2; // at least 1 m view
  const cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;
  const scale = Math.min(w, h) / span;
  // robot x points up, robot y points left (ROS convention)
  const toPx = (x, y) => [w / 2 - (y - cy) * scale, h / 2 - (x - cx) * scale];

  // 0.5 m grid
  ctx.strokeStyle = colors.grid; ctx.lineWidth = 1;
  const step = 0.5;
  for (let gx = Math.floor((cx - span) / step) * step; gx <= cx + span; gx += step) {
    const [, py] = toPx(gx, 0); ctx.beginPath(); ctx.moveTo(0, py); ctx.lineTo(w, py); ctx.stroke();
  }
  for (let gy = Math.floor((cy - span) / step) * step; gy <= cy + span; gy += step) {
    const [px] = toPx(0, gy); ctx.beginPath(); ctx.moveTo(px, 0); ctx.lineTo(px, h); ctx.stroke();
  }

  ctx.strokeStyle = colors.accent; ctx.lineWidth = 2; ctx.beginPath();
  hs.v.forEach(([x, y], i) => { const [px, py] = toPx(x, y); if (i) ctx.lineTo(px, py); else ctx.moveTo(px, py); });
  ctx.stroke();

  const [px, py] = toPx(p[0], p[1]);
  const yr = (yaw || 0) * Math.PI / 180;
  const [hx, hy] = toPx(p[0] + Math.cos(yr) * 0.25 * span / 2, p[1] + Math.sin(yr) * 0.25 * span / 2);
  ctx.strokeStyle = colors.text; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(hx, hy); ctx.stroke();
  ctx.fillStyle = colors.accent; ctx.beginPath(); ctx.arc(px, py, 5, 0, 2 * Math.PI); ctx.fill();
  ctx.fillStyle = colors.muted; ctx.font = "11px system-ui, sans-serif"; ctx.textAlign = "left";
  ctx.fillText("grid 0.5 m · x up · y left", 6, h - 6);
}

// ---------- raw fields ----------

function flatten(value, path, out) {
  if (value === null || value === undefined) { out.nulls.push(path); return; }
  if (isNumArray(value)) { out.numeric.push([path, value]); return; }
  if (Array.isArray(value) || typeof value !== "object") {
    if (typeof value === "number" && !path.endsWith("timestamp_ns")) out.numeric.push([path, [value]]);
    else out.other.push([path, value]);
    return;
  }
  for (const [k, v] of Object.entries(value)) flatten(v, path ? `${path}.${k}` : k, out);
}

const rawRows = new Map();

function renderRaw(s, t) {
  const out = { numeric: [], other: [], nulls: [] };
  flatten(s, "", out);
  for (const [path, vals] of out.numeric) history.push(`raw.${path}`, t, vals);

  const open = $("raw-details").open;
  if (!open) return;
  $("raw-nulls").textContent = out.nulls.length ? `No data (null): ${out.nulls.join(", ")}` : "";
  const table = $("raw");
  if (!table.firstChild) table.append(el("tr", {}, ...["Field", "Value", `Last ${WINDOW_S} s`].map((x) => el("th", { text: x }))));
  for (const [path, vals] of [...out.numeric, ...out.other]) {
    let row = rawRows.get(path);
    if (!row) {
      const valCell = el("td", { class: "vals" });
      const sparkCell = el("td", { class: "spark" });
      if (out.numeric.some(([p]) => p === path)) sparkCell.append(chart(`raw.${path}`, [], { legend: false, cls: "" }).root);
      table.append(el("tr", {}, el("td", { text: path }), valCell, sparkCell));
      row = valCell;
      rawRows.set(path, row);
    }
    row.textContent = Array.isArray(vals) && vals.every((v) => typeof v === "number")
      ? vals.map((v) => fmt(v, 4)).join(", ")
      : JSON.stringify(vals);
  }
}

// ---------- render loop ----------

function render() {
  renderPending = false;
  if (!latest) return;
  const { status, data } = latest;
  renderHeader(status, data);
  if (!data) return;
  const s = data.states || {};
  const t = data.timestamps.states / 1e9;
  const colors = readColors();
  renderAlerts(s);
  renderCameras(data);
  renderJoints(s, t);
  renderWrench(s, t);
  renderPoses(s);
  renderTrajectory(s, t, colors);
  renderRaw(s, t);
  for (const c of charts.values()) c.draw(colors, t);
}

function scheduleRender() {
  if (!renderPending) { renderPending = true; requestAnimationFrame(render); }
}

$("raw-details").addEventListener("toggle", scheduleRender);

function connect() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws`);
  ws.onmessage = (ev) => { latest = JSON.parse(ev.data); scheduleRender(); };
  ws.onclose = () => {
    renderHeader({ connected: false, last_error: "viewer server unreachable" }, null);
    setTimeout(connect, 1000);
  };
}

connect();

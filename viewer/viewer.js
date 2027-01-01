/* SmartQuick trace viewer. Vanilla JavaScript: no dependencies, no eval.
   The journal is untrusted data: every string from it reaches the page through
   textContent (or attributes), never through HTML parsing. */
(function () {
  "use strict";

  var root = document.getElementById("sq-viewer");
  if (!root) return;

  var STEP_MS = 1200;
  var reduceMotion = false;
  try {
    reduceMotion = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  } catch (err) { reduceMotion = false; }

  var KNOWN_TYPES = { start: 1, turn: 1, model: 1, tool: 1, note: 1, edit: 1, checkpoint: 1, meter: 1, end: 1 };
  var TABS = [
    { id: "harness", label: "Harness" },
    { id: "conversation", label: "Conversation" },
    { id: "meter", label: "Meter" }
  ];

  /* ---------- data ---------- */

  function readTrace() {
    var node = document.getElementById("trace");
    if (!node) return [];
    try {
      var parsed = JSON.parse(node.textContent || "[]");
      return Array.isArray(parsed) ? parsed : [];
    } catch (err) {
      return [];
    }
  }

  var events = readTrace().map(function (e) {
    return e && typeof e === "object" && !Array.isArray(e) ? e : {};
  });
  var total = events.length;

  /* ---------- generic helpers ---------- */

  function make(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function num(v) {
    return typeof v === "number" && isFinite(v) ? v : null;
  }

  function asText(v, fallback) {
    if (v === undefined || v === null) return fallback;
    if (typeof v === "string") return v;
    if (typeof v === "number" || typeof v === "boolean") return String(v);
    try { return JSON.stringify(v); } catch (err) { return fallback; }
  }

  function oneLine(s) {
    return String(s).replace(/\s+/g, " ").trim();
  }

  function clip(s, n) {
    s = String(s);
    return s.length > n ? s.slice(0, n - 1) + "…" : s;
  }

  function pad2(n) {
    n = Math.round(n);
    return n < 10 ? "0" + n : String(n);
  }

  function fmtInt(n) {
    return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  }

  function fmtMs(ms) {
    if (ms === null) return "";
    if (Math.abs(ms) >= 1000) return (Math.round((ms / 1000) * 100) / 100) + " s";
    return Math.round(ms) + " ms";
  }

  function fmtSecs(s) {
    if (s === null) return "—";
    if (s < 60) {
      var r = Math.round(s * 10) / 10;
      return (Math.abs(r - Math.round(r)) < 1e-9 ? fmtInt(r) : r.toFixed(1)) + " s";
    }
    var m = Math.floor(s / 60);
    var rest = Math.round(s - m * 60);
    if (rest === 60) { m += 1; rest = 0; }
    return m + "m " + pad2(rest) + "s";
  }

  function fmtCost(c) {
    if (c === null) return "—";
    var sign = c < 0 ? "−$" : "$";
    var a = Math.abs(c);
    if (a === 0) return "$0.00";
    if (a < 0.01) return sign + a.toFixed(4);
    return sign + a.toFixed(2);
  }

  function deltaText(d) {
    if (d < 0) return "−" + fmtInt(-d) + " B";
    if (d > 0) return "+" + fmtInt(d) + " B";
    return "0 B";
  }

  function kindClass(kind) {
    if (kind === "prompt" || kind === "tool" || kind === "loop" || kind === "transcript") return kind;
    return "other";
  }

  function actionClass(action) {
    if (action === "created" || action === "changed" || action === "deleted" || action === "broken") return action;
    return "changed";
  }

  function fileStatus(action) {
    if (action === "broken") return "broken";
    if (action === "deleted") return "deleted";
    if (action === "created") return "created";
    return "changed";
  }

  function isTranscriptEdit(ev) {
    return ev.type === "edit" && (ev.kind === "transcript" || ev.path === "transcript.json");
  }

  function isFileEdit(ev) {
    return ev.type === "edit" && !isTranscriptEdit(ev);
  }

  function compactArgs(args) {
    if (args === undefined || args === null) return "";
    if (typeof args === "string") return clip(oneLine(args), 84);
    if (typeof args !== "object") return clip(String(args), 84);
    var keys;
    try { keys = Object.keys(args); } catch (err) { keys = []; }
    if (keys.length === 1 && keys[0] === "command" && typeof args.command === "string") {
      var lines = args.command.replace(/\r\n/g, "\n").split("\n");
      var out = clip(oneLine(lines[0]), 84);
      if (lines.length > 1) out += " …(+" + (lines.length - 1) + " lines)";
      return out;
    }
    var json;
    try { json = JSON.stringify(args); } catch (err) { json = String(args); }
    return clip(oneLine(json || ""), 84);
  }

  function diffStats(diff) {
    if (typeof diff !== "string" || !diff) return null;
    var add = 0, del = 0;
    diff.replace(/\r\n/g, "\n").split("\n").forEach(function (line) {
      if (line.indexOf("+++") === 0 || line.indexOf("---") === 0) return;
      if (line.charAt(0) === "+") add += 1;
      else if (line.charAt(0) === "-") del += 1;
    });
    if (!add && !del) return null;
    return { add: add, del: del };
  }

  function resultToText(result) {
    if (result === undefined || result === null) return "(no result recorded)";
    if (typeof result === "string") return result;
    try { return JSON.stringify(result, null, 2); } catch (err) { return String(result); }
  }

  function meterLineFromFields(ev) {
    var parts = ["[sq]"];
    var tn = num(ev.turn);
    if (tn !== null) parts.push("turn " + tn);
    var ctx = num(ev.context);
    if (ctx !== null) parts.push("context " + fmtInt(ctx) + " tok");
    var inp = num(ev.input);
    if (inp !== null) parts.push("in " + fmtInt(inp));
    var out = num(ev.output);
    if (out !== null) parts.push("out " + fmtInt(out));
    var cost = num(ev.cost);
    if (cost !== null) parts.push(fmtCost(cost));
    var el = num(ev.elapsed_s);
    if (el !== null) parts.push(fmtSecs(el));
    return parts.join(" | ");
  }

  function icon(kind, cls) {
    var paths = {
      play: "M8 5.5v13l11-6.5z",
      pause: "M7 5h3.5v14H7zM13.5 5H17v14h-3.5z",
      prev: "M14.5 5.5 8 12l6.5 6.5",
      next: "M9.5 5.5 16 12l-6.5 6.5",
      chevron: "M6 9l6 6 6-6"
    };
    var ns = "http" + "://www.w3.org/2000/svg";
    var svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    if (cls) svg.setAttribute("class", cls);
    var p = document.createElementNS(ns, "path");
    if (kind === "play" || kind === "pause") {
      p.setAttribute("fill", "currentColor");
      p.setAttribute("stroke", "none");
    } else {
      p.setAttribute("fill", "none");
      p.setAttribute("stroke", "currentColor");
      p.setAttribute("stroke-width", "2.4");
      p.setAttribute("stroke-linecap", "round");
      p.setAttribute("stroke-linejoin", "round");
    }
    p.setAttribute("d", paths[kind] || "");
    svg.appendChild(p);
    return svg;
  }

  /* ---------- derived model ---------- */

  var startEv = null, endEv = null, lastMeter = null;
  var i0;
  for (i0 = 0; i0 < total; i0++) {
    var e0 = events[i0];
    if (!startEv && e0.type === "start") startEv = e0;
    if (e0.type === "end") endEv = e0;
    if (e0.type === "meter") lastMeter = e0;
  }

  var groups = [], groupByTurn = {}, eventTurn = new Array(total);
  var lastTurn = 0;
  for (i0 = 0; i0 < total; i0++) {
    var ev0 = events[i0], t0;
    if (ev0.type === "start") {
      t0 = 0;
    } else {
      var tn0 = num(ev0.turn);
      if (tn0 !== null && tn0 > 0) { t0 = tn0; lastTurn = tn0; }
      else { t0 = lastTurn || 0; }
    }
    eventTurn[i0] = t0;
    if (!groupByTurn[t0]) {
      groupByTurn[t0] = { turn: t0, indices: [] };
      groups.push(groupByTurn[t0]);
    }
    groupByTurn[t0].indices.push(i0);
  }
  groups.sort(function (a, b) { return a.turn - b.turn; });

  var turnInfo = {};
  for (i0 = 0; i0 < total; i0++) {
    var et0 = events[i0];
    if (et0.type === "turn") {
      var tt0 = num(et0.turn);
      if (tt0 !== null && !turnInfo[tt0]) {
        turnInfo[tt0] = { index: i0, tools: Array.isArray(et0.tools) ? et0.tools : null, context_chars: num(et0.context_chars), prompt_sha: et0.prompt_sha };
      }
    }
  }

  // Tool calls in a model event that never got a matching tool event:
  // each call is matched to the first unanswered tool event with the same name.
  var uncoveredCalls = {};
  groups.forEach(function (g) {
    var entries = [];
    g.indices.forEach(function (idx) {
      var ev = events[idx];
      if (ev.type === "model" && Array.isArray(ev.tool_calls)) {
        ev.tool_calls.forEach(function (call) {
          if (call && typeof call === "object") entries.push({ owner: idx, call: call, done: false });
        });
      } else if (ev.type === "tool") {
        var found = null, j;
        for (j = 0; j < entries.length; j++) {
          if (!entries[j].done && entries[j].call.name === ev.name) { found = entries[j]; break; }
        }
        if (!found) {
          for (j = 0; j < entries.length; j++) {
            if (!entries[j].done) { found = entries[j]; break; }
          }
        }
        if (found) found.done = true;
      }
    });
    entries.forEach(function (en) {
      if (en.done) return;
      if (!uncoveredCalls[en.owner]) uncoveredCalls[en.owner] = [];
      uncoveredCalls[en.owner].push(en.call);
    });
  });

  var stats = {
    task: "(no task recorded)",
    model: "—",
    turns: null,
    tokensIn: null,
    tokensOut: null,
    tokens: null,
    cost: null,
    duration: null
  };
  if (startEv) {
    if (typeof startEv.task === "string" && startEv.task) stats.task = startEv.task;
    if (startEv.model !== undefined && startEv.model !== null && startEv.model !== "") stats.model = String(startEv.model);
  }
  var sumIn = 0, sumOut = 0, sawUsage = false;
  for (i0 = 0; i0 < total; i0++) {
    var mEv = events[i0];
    if (mEv.type !== "model") continue;
    var u0 = mEv.usage && typeof mEv.usage === "object" ? mEv.usage : null;
    if (!u0) continue;
    var ui0 = num(u0.input), uo0 = num(u0.output);
    if (ui0 !== null || uo0 !== null) {
      sawUsage = true;
      sumIn += ui0 || 0;
      sumOut += uo0 || 0;
    }
  }
  if (sawUsage) {
    stats.tokensIn = sumIn;
    stats.tokensOut = sumOut;
    stats.tokens = sumIn + sumOut;
  } else if (lastMeter) {
    var mi0 = num(lastMeter.input), mo0 = num(lastMeter.output);
    if (mi0 !== null || mo0 !== null) {
      stats.tokensIn = mi0 || 0;
      stats.tokensOut = mo0 || 0;
      stats.tokens = stats.tokensIn + stats.tokensOut;
    }
  }
  if (lastMeter) {
    var c0 = num(lastMeter.cost);
    if (c0 !== null) stats.cost = c0;
  }
  var dur0 = endEv ? num(endEv.elapsed_s) : null;
  if (dur0 === null && lastMeter) dur0 = num(lastMeter.elapsed_s);
  if (dur0 === null && total > 1) {
    var tb0 = num(events[0].t), te0 = num(events[total - 1].t);
    if (tb0 !== null && te0 !== null && te0 >= tb0) dur0 = te0 - tb0;
  }
  stats.duration = dur0;
  var turns0 = endEv ? num(endEv.turns) : null;
  if (turns0 === null || !turns0) {
    var maxTurn0 = 0;
    for (i0 = 0; i0 < total; i0++) { if (eventTurn[i0] > maxTurn0) maxTurn0 = eventTurn[i0]; }
    turns0 = maxTurn0 || null;
  }
  stats.turns = turns0;

  /* ---------- state ---------- */

  var state = {
    current: total ? total - 1 : 0,
    playing: false,
    timer: null,
    tab: "harness",
    pinnedFile: false,
    selectedPath: null
  };

  var rowEls = new Array(total);
  var tabButtons = {};
  var panels = {};
  var timelineEl = null;
  var posNumEl = null, posLabelEl = null, progressFill = null;
  var playBtn = null, playLabel = null, playIcoWrap = null;
  var prevBtnEl = null, nextBtnEl = null;

  /* ---------- timeline rows ---------- */

  function buildRow(i) {
    var ev = events[i];
    var type = typeof ev.type === "string" ? ev.type : "";
    var known = KNOWN_TYPES[type] ? type : "unknown";
    var row = make("div", "sqv-ev sqv-ev-" + known);
    row.setAttribute("data-i", String(i));
    row.setAttribute("tabindex", "0");

    if (known === "start") {
      row.appendChild(make("span", "sqv-chip sqv-chip-start", "start"));
      var mS = make("div", "sqv-ev-main");
      if (typeof ev.task === "string" && ev.task) mS.appendChild(make("p", "sqv-text", ev.task));
      var bS = [];
      if (ev.model) bS.push("model " + String(ev.model));
      if (ev.version) bS.push("v" + String(ev.version));
      if (ev.python) bS.push("python " + String(ev.python));
      if (ev.platform) bS.push(String(ev.platform));
      if (ev.freeze === true) bS.push("freeze");
      if (ev.base_url) bS.push(String(ev.base_url));
      if (bS.length) mS.appendChild(make("div", "sqv-meta", bS.join(" · ")));
      row.appendChild(mS);
      return row;
    }

    if (known === "turn") {
      row.appendChild(make("span", "sqv-chip sqv-chip-turn", "turn"));
      var mT = make("div", "sqv-ev-main sqv-ev-inline");
      var toolsText = Array.isArray(ev.tools) && ev.tools.length
        ? ev.tools.map(function (t) { return asText(t, "?"); }).join(", ")
        : "no tools listed";
      mT.appendChild(make("span", "sqv-args", "tools: " + toolsText));
      var bT = [];
      if (ev.prompt_sha) bT.push("prompt " + String(ev.prompt_sha));
      var ccT = num(ev.context_chars);
      if (ccT !== null) bT.push("context " + fmtInt(ccT) + " chars");
      if (bT.length) mT.appendChild(make("span", "sqv-tool-meta", bT.join(" · ")));
      row.appendChild(mT);
      return row;
    }

    if (known === "model") {
      var uM = ev.usage && typeof ev.usage === "object" ? ev.usage : null;
      row.appendChild(make("span", "sqv-chip sqv-chip-model", "model"));
      var mM = make("div", "sqv-ev-main");
      if (typeof ev.content === "string" && ev.content.trim()) mM.appendChild(make("p", "sqv-text", ev.content));
      else mM.appendChild(make("p", "sqv-text sqv-text-muted", "(no text)"));
      var bM = [];
      var latM = num(ev.latency_ms);
      if (latM !== null) bM.push(fmtMs(latM));
      if (uM) {
        var uiM = num(uM.input), uoM = num(uM.output), ucM = num(uM.cached);
        if (uiM !== null || uoM !== null) bM.push("in " + fmtInt(uiM || 0) + " · out " + fmtInt(uoM || 0));
        if (ucM !== null && ucM > 0) bM.push("cached " + fmtInt(ucM));
      }
      if (ev.stream === true) bM.push("streamed");
      if (bM.length) mM.appendChild(make("div", "sqv-meta", bM.join(" · ")));
      var uncM = uncoveredCalls[i] || [];
      uncM.forEach(function (call) {
        var cdiv = make("div", "sqv-call");
        cdiv.appendChild(make("span", "sqv-call-tag", "call"));
        cdiv.appendChild(make("span", "sqv-call-name", asText(call.name, "?")));
        cdiv.appendChild(make("span", "sqv-call-args", compactArgs(call.args)));
        mM.appendChild(cdiv);
      });
      row.appendChild(mM);
      return row;
    }

    if (known === "tool") {
      var err = ev.error === true;
      row.appendChild(make("span", "sqv-chip sqv-chip-tool" + (err ? " sqv-chip-error" : ""), asText(ev.name, "tool")));
      var mTool = make("div", "sqv-ev-main");
      var line = make("div", "sqv-ev-inline");
      var argText = compactArgs(ev.args);
      if (argText) line.appendChild(make("span", "sqv-args", argText));
      var msT = num(ev.ms);
      var tb = [];
      if (msT !== null) tb.push(fmtMs(msT));
      if (err) tb.push("error");
      if (ev.truncated === true) tb.push("cut at 4000 chars");
      if (tb.length) {
        var metaT = make("span", "sqv-tool-meta");
        tb.forEach(function (t, ti) {
          if (ti) metaT.appendChild(document.createTextNode(" · "));
          if (t === "error") metaT.appendChild(make("span", "sqv-err", t));
          else metaT.appendChild(document.createTextNode(t));
        });
        line.appendChild(metaT);
      }
      mTool.appendChild(line);

      var resultText = resultToText(ev.result);
      var emptyResult = resultText === "";
      var toggle = make("button", "sqv-toggle" + (err ? " sqv-toggle-error" : ""));
      toggle.type = "button";
      toggle.setAttribute("aria-expanded", "false");
      toggle.setAttribute("aria-label", "Show result of " + asText(ev.name, "tool") + " call");
      toggle.appendChild(icon("chevron"));
      toggle.appendChild(make("span", "", "result"));
      var box = make("div", "sqv-result");
      box.hidden = true;
      var rmb = ["result"];
      if (msT !== null) rmb.push(fmtMs(msT));
      var lineCount = emptyResult ? 0 : resultText.replace(/\r\n/g, "\n").split("\n").length;
      if (emptyResult) rmb.push("empty");
      else rmb.push(lineCount + (lineCount === 1 ? " line" : " lines"));
      if (err) rmb.push("error");
      if (ev.truncated === true) rmb.push("cut at 4000 chars");
      box.appendChild(make("div", "sqv-result-meta", rmb.join(" · ")));
      box.appendChild(make("pre", "sqv-pre" + (err ? " sqv-pre-error" : "") + (!err && emptyResult ? " sqv-pre-muted" : ""), emptyResult ? "(no output)" : resultText));
      toggle.addEventListener("click", function (event) {
        event.stopPropagation();
        var opening = box.hidden;
        box.hidden = !opening;
        toggle.setAttribute("aria-expanded", opening ? "true" : "false");
      });
      mTool.appendChild(toggle);
      mTool.appendChild(box);
      row.appendChild(mTool);
      if (err) row.classList.add("sqv-ev-error");
      return row;
    }

    if (known === "edit") {
      var kind = typeof ev.kind === "string" && ev.kind ? ev.kind : "other";
      var kcls = kindClass(kind);
      var action = typeof ev.action === "string" && ev.action ? ev.action : "changed";
      var broken = action === "broken";
      row.appendChild(make("span", "sqv-chip sqv-k-" + kcls + (broken ? " sqv-chip-broken" : ""), kind));
      var mE = make("div", "sqv-ev-main sqv-ev-inline");
      if (broken) {
        var mark = make("span", "sqv-warnmark", "⚠");
        mark.setAttribute("aria-hidden", "true");
        mE.appendChild(mark);
      }
      mE.appendChild(make("span", "sqv-path", asText(ev.path, "(unknown file)")));
      mE.appendChild(make("span", "sqv-action sqv-action-" + actionClass(action), action));
      var dst = diffStats(ev.diff);
      if (dst) {
        var ds = make("span", "sqv-diffstat");
        ds.appendChild(make("span", "sqv-add", "+" + fmtInt(dst.add)));
        ds.appendChild(document.createTextNode(" "));
        ds.appendChild(make("span", "sqv-del", "−" + fmtInt(dst.del)));
        mE.appendChild(ds);
      }
      if (kcls === "transcript") {
        var dlt = num(ev.delta);
        if (dlt !== null) mE.appendChild(make("span", "sqv-diffstat", deltaText(dlt)));
      }
      row.appendChild(mE);
      if (broken) row.classList.add("sqv-ev-broken");
      return row;
    }

    if (known === "note") {
      row.appendChild(make("span", "sqv-chip sqv-chip-note", "note"));
      var mN = make("div", "sqv-ev-main");
      mN.appendChild(make("p", "sqv-text", asText(ev.text, "(empty note)")));
      row.appendChild(mN);
      return row;
    }

    if (known === "checkpoint") {
      row.appendChild(make("span", "sqv-chip sqv-chip-quiet", "checkpoint"));
      var mC = make("div", "sqv-ev-main sqv-ev-inline");
      mC.appendChild(make("span", "sqv-checkpoint-dir", asText(ev.dir, "(no dir)")));
      row.appendChild(mC);
      return row;
    }

    if (known === "meter") {
      row.appendChild(make("span", "sqv-chip sqv-chip-quiet", "meter"));
      var mMt = make("div", "sqv-ev-main");
      var lineTxt = typeof ev.line === "string" && ev.line ? ev.line : meterLineFromFields(ev);
      mMt.appendChild(make("span", "sqv-meter-line", lineTxt));
      row.appendChild(mMt);
      return row;
    }

    if (known === "end") {
      var reason = typeof ev.reason === "string" && ev.reason ? ev.reason : "ended";
      var apiError = reason === "api_error";
      row.appendChild(make("span", "sqv-chip sqv-chip-end" + (apiError ? " sqv-chip-error" : ""), "end"));
      var mEnd = make("div", "sqv-ev-main sqv-ev-inline");
      if (apiError) {
        var wEnd = make("span", "sqv-warnmark", "⚠");
        wEnd.setAttribute("aria-hidden", "true");
        mEnd.appendChild(wEnd);
      }
      mEnd.appendChild(make("span", "sqv-action sqv-action-" + (apiError ? "broken" : "changed"), reason));
      var eBits = [];
      var eTurns = num(ev.turns);
      if (eTurns !== null) eBits.push(fmtInt(eTurns) + (eTurns === 1 ? " turn" : " turns"));
      var eEl = num(ev.elapsed_s);
      if (eEl !== null) eBits.push(fmtSecs(eEl));
      if (eBits.length) mEnd.appendChild(make("span", "sqv-tool-meta", eBits.join(" · ")));
      row.appendChild(mEnd);
      if (apiError) row.classList.add("sqv-ev-error");
      return row;
    }

    // unknown event type
    row.appendChild(make("span", "sqv-chip sqv-chip-quiet", clip(type || "event", 14)));
    var mU = make("div", "sqv-ev-main");
    var summary = "";
    try { summary = JSON.stringify(ev); } catch (errU) { summary = ""; }
    mU.appendChild(make("span", "sqv-args", clip(oneLine(summary), 140)));
    row.appendChild(mU);
    return row;
  }

  /* ---------- shell ---------- */

  function statBox(label, value, sub) {
    var box = make("div", "sqv-stat");
    box.appendChild(make("dt", "", label));
    var dd = make("dd", "", value);
    if (sub) dd.appendChild(make("span", "sqv-stat-sub", sub));
    box.appendChild(dd);
    return box;
  }

  function buildShell() {
    root.textContent = "";

    if (!total) {
      var emptyPanel = make("div", "sqv-panel");
      emptyPanel.appendChild(make("p", "sqv-empty", "This trace is empty — there are no journal events to show."));
      root.appendChild(emptyPanel);
      return;
    }

    // header
    var head = make("header", "sqv-head");
    var taskBox = make("div", "sqv-task");
    taskBox.appendChild(make("span", "sqv-eyebrow", "Task"));
    var taskText = make("p", "sqv-task-text", stats.task);
    taskText.title = stats.task;
    taskBox.appendChild(taskText);
    head.appendChild(taskBox);

    var dl = make("dl", "sqv-stats");
    dl.appendChild(statBox("Model", stats.model));
    dl.appendChild(statBox("Turns", stats.turns !== null ? fmtInt(stats.turns) : "—"));
    dl.appendChild(statBox(
      "Tokens",
      stats.tokens !== null ? fmtInt(stats.tokens) : "—",
      stats.tokens !== null ? fmtInt(stats.tokensIn) + " in · " + fmtInt(stats.tokensOut) + " out" : ""
    ));
    dl.appendChild(statBox("Cost", fmtCost(stats.cost)));
    dl.appendChild(statBox("Duration", fmtSecs(stats.duration)));
    head.appendChild(dl);
    root.appendChild(head);

    // playback bar
    var bar = make("div", "sqv-bar");
    bar.setAttribute("role", "group");
    bar.setAttribute("aria-label", "Trace playback");

    playBtn = make("button", "sqv-btn sqv-play");
    playBtn.type = "button";
    playIcoWrap = make("span", "sqv-ico");
    playLabel = make("span", "sqv-play-label", "Play");
    playBtn.appendChild(playIcoWrap);
    playBtn.appendChild(playLabel);
    playBtn.addEventListener("click", togglePlay);
    bar.appendChild(playBtn);

    prevBtnEl = make("button", "sqv-btn sqv-step");
    prevBtnEl.type = "button";
    prevBtnEl.setAttribute("aria-label", "Previous event");
    prevBtnEl.title = "Previous event (←)";
    prevBtnEl.appendChild(icon("prev"));
    prevBtnEl.addEventListener("click", function () { goTo(state.current - 1, true); });
    bar.appendChild(prevBtnEl);

    nextBtnEl = make("button", "sqv-btn sqv-step");
    nextBtnEl.type = "button";
    nextBtnEl.setAttribute("aria-label", "Next event");
    nextBtnEl.title = "Next event (→)";
    nextBtnEl.appendChild(icon("next"));
    nextBtnEl.addEventListener("click", function () { goTo(state.current + 1, true); });
    bar.appendChild(nextBtnEl);

    var posEl = make("span", "sqv-pos");
    posNumEl = make("span", "sqv-pos-n", "");
    posEl.appendChild(posNumEl);
    posEl.appendChild(document.createTextNode(" / " + fmtInt(total)));
    bar.appendChild(posEl);

    var prog = make("div", "sqv-progress");
    prog.setAttribute("aria-hidden", "true");
    progressFill = make("span", "sqv-progress-fill");
    prog.appendChild(progressFill);
    bar.appendChild(prog);

    posLabelEl = make("span", "sqv-pos-label", "");
    bar.appendChild(posLabelEl);
    bar.appendChild(make("span", "sqv-hint", "← → step · Space play"));
    root.appendChild(bar);

    // body
    var body = make("div", "sqv-body");

    timelineEl = make("section", "sqv-timeline");
    timelineEl.setAttribute("aria-label", "Timeline of turns");
    var ol = make("ol", "sqv-turns");
    groups.forEach(function (g) {
      var li = make("li", "sqv-turn");
      li.setAttribute("data-turn", String(g.turn));
      var info = turnInfo[g.turn];
      var headEl = make("div", "sqv-turn-head");
      headEl.setAttribute("tabindex", "0");
      headEl.setAttribute("role", "button");
      headEl.appendChild(make("span", "sqv-turn-label", g.turn > 0 ? "turn " + pad2(g.turn) : "start"));
      if (info && info.tools && info.tools.length) {
        var toolsEl = make("span", "sqv-turn-tools");
        info.tools.forEach(function (name) { toolsEl.appendChild(make("span", "", asText(name, "?"))); });
        headEl.appendChild(toolsEl);
      }
      var metaBits = [];
      if (info) {
        if (info.context_chars !== null) metaBits.push("ctx " + fmtInt(info.context_chars) + " chars");
        if (info.prompt_sha) metaBits.push("prompt " + String(info.prompt_sha));
      }
      if (metaBits.length) headEl.appendChild(make("span", "sqv-turn-meta", metaBits.join(" · ")));
      var targetIdx = info && typeof info.index === "number" ? info.index : g.indices[0];
      headEl.setAttribute("data-index", String(targetIdx));
      li.appendChild(headEl);
      var bodyEl = make("div", "sqv-turn-body");
      g.indices.forEach(function (idx) {
        var row = buildRow(idx);
        rowEls[idx] = row;
        bodyEl.appendChild(row);
      });
      li.appendChild(bodyEl);
      ol.appendChild(li);
    });
    timelineEl.appendChild(ol);
    body.appendChild(timelineEl);

    var detail = make("section", "sqv-detail");
    detail.setAttribute("aria-label", "Trace details");
    var tabs = make("div", "sqv-tabs");
    tabs.setAttribute("role", "tablist");
    tabs.setAttribute("aria-label", "Detail views");
    TABS.forEach(function (t, tabIndex) {
      var b = make("button", "sqv-tab");
      b.type = "button";
      b.setAttribute("role", "tab");
      b.setAttribute("id", "sqv-tab-" + t.id);
      b.setAttribute("aria-controls", "sqv-panel-" + t.id);
      var on = t.id === state.tab;
      b.setAttribute("aria-selected", on ? "true" : "false");
      b.setAttribute("tabindex", on ? "0" : "-1");
      b.appendChild(make("span", "", t.label));
      b.addEventListener("click", function () { setTab(t.id); });
      b.addEventListener("keydown", function (event) {
        var next = -1;
        if (event.key === "ArrowRight") next = (tabIndex + 1) % TABS.length;
        else if (event.key === "ArrowLeft") next = (tabIndex - 1 + TABS.length) % TABS.length;
        else if (event.key === "Home") next = 0;
        else if (event.key === "End") next = TABS.length - 1;
        if (next === -1) return;
        event.preventDefault();
        event.stopPropagation();
        var target = TABS[next];
        setTab(target.id);
        if (tabButtons[target.id]) tabButtons[target.id].focus();
      });
      tabButtons[t.id] = b;
      tabs.appendChild(b);
    });
    detail.appendChild(tabs);
    TABS.forEach(function (t) {
      var p = make("div", "sqv-panel");
      p.setAttribute("role", "tabpanel");
      p.setAttribute("id", "sqv-panel-" + t.id);
      p.setAttribute("aria-labelledby", "sqv-tab-" + t.id);
      p.hidden = t.id !== state.tab;
      panels[t.id] = p;
      detail.appendChild(p);
    });
    body.appendChild(detail);
    root.appendChild(body);
  }

  /* ---------- panels ---------- */

  function renderDiff(text) {
    var box = make("div", "sqv-diff");
    var lines = String(text).replace(/\r\n/g, "\n").split("\n");
    while (lines.length && lines[lines.length - 1] === "") lines.pop();
    lines.forEach(function (line) {
      var cls = "sqv-dl";
      if (line.indexOf("+++") === 0 || line.indexOf("---") === 0) cls += " sqv-dl-file";
      else if (line.indexOf("@@") === 0) cls += " sqv-dl-hunk";
      else if (line.charAt(0) === "+") cls += " sqv-dl-add";
      else if (line.charAt(0) === "-") cls += " sqv-dl-del";
      else cls += " sqv-dl-ctx";
      box.appendChild(make("div", cls, line === "" ? " " : line));
    });
    return box;
  }

  function renderCode(text) {
    var pre = make("pre", "sqv-code");
    var lines = String(text).replace(/\r\n/g, "\n").split("\n");
    if (lines.length > 1 && lines[lines.length - 1] === "") lines.pop();
    lines.forEach(function (line) {
      pre.appendChild(make("span", "sqv-line", line === "" ? " " : line));
    });
    return pre;
  }

  function collectEdits(cur) {
    var list = [];
    for (var i = 0; i <= cur && i < total; i++) {
      var ev = events[i];
      if (ev.type === "edit") list.push({ index: i, ev: ev, turn: eventTurn[i] });
    }
    return list;
  }

  function renderHarness(pane) {
    var cur = state.current;
    var edits = collectEdits(cur);
    var map = {}, order = [];
    function ensure(path, kind) {
      if (typeof path !== "string" || !path) return;
      if (!map[path]) {
        map[path] = { path: path, kind: kind || "other", edits: [] };
        order.push(path);
      }
    }
    ensure("prompt.md", "prompt");
    ensure("loop.py", "loop");
    edits.forEach(function (e) { if (!isTranscriptEdit(e.ev)) ensure(e.ev.path, e.ev.kind); });
    edits.forEach(function (e) {
      if (!isTranscriptEdit(e.ev) && map[e.ev.path]) map[e.ev.path].edits.push(e);
    });
    var headOrder = ["prompt.md", "loop.py"];
    order.sort(function (a, b) {
      var ia = headOrder.indexOf(a), ib = headOrder.indexOf(b);
      if (ia !== -1 || ib !== -1) {
        if (ia === -1) return 1;
        if (ib === -1) return -1;
        return ia - ib;
      }
      return a < b ? -1 : a > b ? 1 : 0;
    });

    var trEdits = [];
    edits.forEach(function (e) { if (isTranscriptEdit(e.ev)) trEdits.push(e); });
    var trDelta = 0, sawDelta = false;
    trEdits.forEach(function (e) {
      var d = num(e.ev.delta);
      if (d !== null) { trDelta += d; sawDelta = true; }
    });

    var curTurn = eventTurn[cur];
    var headLine = make("div", "sqv-panel-head");
    headLine.appendChild(make("span", "", "after event " + fmtInt(cur + 1) + " of " + fmtInt(total) + (curTurn > 0 ? " · turn " + pad2(curTurn) : "")));
    var trText = "transcript.json: ";
    if (!trEdits.length) trText += "0 edits so far";
    else trText += trEdits.length + (trEdits.length === 1 ? " edit" : " edits") + " so far" + (sawDelta ? " · " + deltaText(trDelta) : "");
    headLine.appendChild(make("span", "sqv-mono", trText));
    pane.appendChild(headLine);

    var selected = null;
    if (state.pinnedFile && typeof state.selectedPath === "string" && map[state.selectedPath]) selected = state.selectedPath;
    if (!selected) {
      for (var k = edits.length - 1; k >= 0; k--) {
        var ek = edits[k];
        if (!isTranscriptEdit(ek.ev) && typeof ek.ev.path === "string" && map[ek.ev.path]) { selected = ek.ev.path; break; }
      }
      if (!selected) selected = "prompt.md";
    }
    state.selectedPath = selected;

    var wrap = make("div", "sqv-harness");
    var tree = make("div", "sqv-tree");
    tree.setAttribute("role", "group");
    tree.setAttribute("aria-label", "Files in .sq after this event");
    tree.appendChild(make("div", "sqv-tree-root", ".sq/"));
    order.forEach(function (path, idx) {
      var f = map[path];
      var last = f.edits.length ? f.edits[f.edits.length - 1] : null;
      var st = last ? fileStatus(last.ev.action) : "unwritten";
      var btn = make("button", "sqv-file" + (path === selected ? " is-active" : ""));
      btn.type = "button";
      btn.setAttribute("data-path", path);
      btn.setAttribute("data-kind", kindClass(f.kind));
      if (path === selected) btn.setAttribute("aria-current", "true");
      var glyph = make("span", "sqv-file-glyph", idx === order.length - 1 ? "└─" : "├─");
      glyph.setAttribute("aria-hidden", "true");
      btn.appendChild(glyph);
      var txt = make("span", "sqv-file-text");
      txt.appendChild(make("span", "sqv-file-name", path));
      var statusText = st === "unwritten" ? "not yet written" : st + (last && last.turn > 0 ? " · turn " + pad2(last.turn) : "");
      txt.appendChild(make("span", "sqv-file-status sqv-st-" + st, statusText));
      btn.appendChild(txt);
      btn.addEventListener("click", function () {
        state.pinnedFile = true;
        state.selectedPath = path;
        refreshDetail();
      });
      tree.appendChild(btn);
    });
    wrap.appendChild(tree);

    var view = make("div", "sqv-fileview");
    var fsel = map[selected];
    var fLast = fsel.edits.length ? fsel.edits[fsel.edits.length - 1] : null;
    var stSel = fLast ? fileStatus(fLast.ev.action) : "unwritten";
    var fvHead = make("div", "sqv-fv-head");
    fvHead.appendChild(make("code", "sqv-fv-path", ".sq/" + selected));
    var badgeText = stSel === "unwritten" ? "not yet written" : stSel + (fLast && fLast.turn > 0 ? " · turn " + pad2(fLast.turn) : "");
    fvHead.appendChild(make("span", "sqv-badge sqv-st-" + stSel, badgeText));
    view.appendChild(fvHead);

    var curEv = events[cur];
    var focusEdit = null, diffLabel = "";
    if (isFileEdit(curEv) && curEv.path === selected) {
      focusEdit = { ev: curEv, turn: eventTurn[cur] };
      diffLabel = "Diff of the selected edit" + (eventTurn[cur] > 0 ? " · turn " + pad2(eventTurn[cur]) : "");
    } else if (fLast) {
      focusEdit = fLast;
      diffLabel = "Diff of the last edit" + (fLast.turn > 0 ? " · turn " + pad2(fLast.turn) : "");
    }
    if (focusEdit) {
      var diffSec = make("div", "sqv-sec");
      diffSec.appendChild(make("div", "sqv-sec-label", diffLabel));
      if (typeof focusEdit.ev.diff === "string" && focusEdit.ev.diff) {
        diffSec.appendChild(renderDiff(focusEdit.ev.diff));
      } else {
        diffSec.appendChild(make("p", "sqv-empty", "No diff was recorded for this edit."));
      }
      view.appendChild(diffSec);
    }

    if (stSel === "unwritten") {
      view.appendChild(make("p", "sqv-empty", "Not yet written. No edit to this file has happened by this point in the trace — its content is whatever the harness started with."));
    } else {
      if (stSel === "broken") {
        view.appendChild(make("p", "sqv-fv-note", "The harness rejected this version because it failed to load, removed the file, and kept a copy under .sq/broken/. The content below is what the model wrote."));
      } else if (stSel === "deleted") {
        view.appendChild(make("p", "sqv-fv-note", "The harness deleted this file. The content below is what it held at deletion."));
      }
      var cSec = make("div", "sqv-sec");
      cSec.appendChild(make("div", "sqv-sec-label", stSel === "deleted" ? "Content at deletion" : "File after the edit"));
      var content = fLast ? fLast.ev.content : undefined;
      if (typeof content === "string" && content.length) {
        cSec.appendChild(renderCode(content));
      } else {
        cSec.appendChild(make("p", "sqv-empty", stSel === "deleted" ? "No content was recorded for this deletion." : "The content was not recorded in the journal for this edit."));
      }
      view.appendChild(cSec);
    }
    wrap.appendChild(view);
    pane.appendChild(wrap);
  }

  function msgCard(roleCls, roleLabel, metaText, bodyNodes) {
    var card = make("div", "sqv-msg sqv-msg-" + roleCls);
    var head = make("div", "sqv-msg-head");
    var roleMod = roleCls === "tool-error" ? "sqv-role-tool sqv-role-error" : "sqv-role-" + roleCls;
    head.appendChild(make("span", "sqv-role " + roleMod, roleLabel));
    if (metaText) head.appendChild(make("span", "sqv-msg-meta", metaText));
    card.appendChild(head);
    (bodyNodes || []).forEach(function (n) { if (n) card.appendChild(n); });
    return card;
  }

  function renderConversation(pane) {
    var cur = state.current;
    var headLine = make("div", "sqv-panel-head");
    headLine.appendChild(make("span", "", "rebuilt from the events: up to event " + fmtInt(cur + 1) + " of " + fmtInt(total)));
    headLine.appendChild(make("span", "", "the messages the model saw"));
    pane.appendChild(headLine);

    var list = make("div", "sqv-conv");
    var count = 0;
    for (var i = 0; i <= cur && i < total; i++) {
      var ev = events[i];
      var turn = eventTurn[i];
      if (ev.type === "start") {
        if (typeof ev.task === "string" && ev.task) {
          list.appendChild(msgCard("user", "user · task", turn > 0 ? "turn " + pad2(turn) : "", [make("p", "sqv-msg-text", ev.task)]));
          count++;
        }
      } else if (ev.type === "model") {
        var mBody = [];
        if (typeof ev.content === "string" && ev.content.trim()) mBody.push(make("p", "sqv-msg-text", ev.content));
        else mBody.push(make("p", "sqv-msg-text sqv-muted", "(no text)"));
        var calls = Array.isArray(ev.tool_calls) ? ev.tool_calls : [];
        calls.forEach(function (call) {
          if (!call || typeof call !== "object") return;
          var cdiv = make("div", "sqv-call");
          cdiv.appendChild(make("span", "sqv-call-tag", "calls"));
          cdiv.appendChild(make("span", "sqv-call-name", asText(call.name, "?")));
          cdiv.appendChild(make("span", "sqv-call-args", compactArgs(call.args)));
          mBody.push(cdiv);
        });
        var mMeta = [];
        if (turn > 0) mMeta.push("turn " + pad2(turn));
        var uC = ev.usage && typeof ev.usage === "object" ? ev.usage : null;
        if (uC) {
          var uiC = num(uC.input), uoC = num(uC.output);
          if (uiC !== null || uoC !== null) mMeta.push("in " + fmtInt(uiC || 0) + " · out " + fmtInt(uoC || 0));
        }
        var latC = num(ev.latency_ms);
        if (latC !== null) mMeta.push(fmtMs(latC));
        list.appendChild(msgCard("assistant", "assistant", mMeta.join(" · "), mBody));
        count++;
      } else if (ev.type === "tool") {
        var errC = ev.error === true;
        var resC = resultToText(ev.result);
        var preC = make("pre", "sqv-msg-pre" + (!errC && resC === "" ? " sqv-muted" : ""), resC === "" ? "(no output)" : resC);
        var tMeta = [];
        if (turn > 0) tMeta.push("turn " + pad2(turn));
        var msC = num(ev.ms);
        if (msC !== null) tMeta.push(fmtMs(msC));
        if (ev.truncated === true) tMeta.push("cut at 4000 chars");
        if (errC) tMeta.push("error");
        list.appendChild(msgCard(errC ? "tool-error" : "tool", "tool result · " + asText(ev.name, "tool"), tMeta.join(" · "), [preC]));
        count++;
      } else if (ev.type === "note") {
        list.appendChild(msgCard("note", "harness note", turn > 0 ? "turn " + pad2(turn) : "", [make("p", "sqv-msg-text", asText(ev.text, "(empty note)"))]));
        count++;
      } else if (ev.type === "meter") {
        var mline = typeof ev.line === "string" && ev.line ? ev.line : meterLineFromFields(ev);
        list.appendChild(msgCard("meter", "meter", "", [make("span", "sqv-meter-line", mline)]));
        count++;
      } else if (isTranscriptEdit(ev)) {
        var dC = num(ev.delta);
        list.appendChild(msgCard("marker", "transcript edit", turn > 0 ? "turn " + pad2(turn) : "", [make("p", "sqv-msg-text", "The harness rewrote transcript.json" + (dC !== null ? " (" + deltaText(dC) + ")" : "") + ". The next turn is sent from the edited conversation.")]));
        count++;
      }
    }
    if (!count) list.appendChild(make("p", "sqv-empty", "No messages up to this event yet."));
    pane.appendChild(list);
  }

  function numOrDash(v) {
    var n = num(v);
    return n === null ? "—" : fmtInt(n);
  }

  function renderMeter(pane) {
    var cur = state.current;
    var curTurn = eventTurn[cur];
    var readings = [];
    for (var i = 0; i <= cur && i < total; i++) {
      var ev = events[i];
      if (ev.type === "meter") readings.push({ index: i, turn: num(ev.turn), ev: ev });
    }
    var headLine = make("div", "sqv-panel-head");
    headLine.appendChild(make("span", "", "meter readings up to event " + fmtInt(cur + 1) + " of " + fmtInt(total)));
    pane.appendChild(headLine);
    if (!readings.length) {
      pane.appendChild(make("p", "sqv-empty", "No meter readings up to this event yet."));
      return;
    }

    var wrap = make("div", "sqv-meter");
    var series = [
      { key: "context", label: "Context tokens", cls: "sqv-s-context" },
      { key: "input", label: "Input tokens", cls: "sqv-s-input" },
      { key: "output", label: "Output tokens", cls: "sqv-s-output" }
    ];
    var maxCost = 0;
    readings.forEach(function (r) {
      var c = num(r.ev.cost);
      if (c !== null && c > maxCost) maxCost = c;
    });
    if (maxCost > 0) series.push({ key: "cost", label: "Cost", cls: "sqv-s-cost" });

    var chart = make("div", "sqv-chart");
    chart.setAttribute("aria-hidden", "true");
    series.forEach(function (s) {
      var values = readings.map(function (r) {
        var v = num(r.ev[s.key]);
        return v === null || v < 0 ? 0 : v;
      });
      var max = Math.max.apply(null, values.concat([0]));
      var row = make("div", "sqv-plot-row");
      var lab = make("div", "sqv-plot-label", s.label);
      lab.appendChild(make("span", "sqv-plot-max", "max " + (s.key === "cost" ? fmtCost(max) : fmtInt(max))));
      row.appendChild(lab);
      var plot = make("div", "sqv-plot");
      values.forEach(function (v, idx) {
        var bar = make("span", "sqv-mbar " + s.cls);
        var h = max > 0 ? Math.round((v / max) * 44) : 0;
        bar.style.height = Math.max(v > 0 ? 3 : 2, h) + "px";
        if (!v) bar.classList.add("is-zero");
        var rturn = readings[idx].turn;
        if (rturn !== null && curTurn === rturn) bar.classList.add("is-sel");
        bar.title = "turn " + (rturn === null ? "?" : pad2(rturn)) + " · " + s.label.toLowerCase() + " " + (s.key === "cost" ? fmtCost(v) : fmtInt(v));
        plot.appendChild(bar);
      });
      row.appendChild(plot);
      chart.appendChild(row);
    });
    var xrow = make("div", "sqv-plot-row");
    xrow.appendChild(make("div", "sqv-plot-label", ""));
    var xlab = make("div", "sqv-plot-x");
    readings.forEach(function (r) {
      xlab.appendChild(make("span", r.turn !== null && r.turn === curTurn ? "is-sel" : "", r.turn === null ? "·" : "t" + pad2(r.turn)));
    });
    xrow.appendChild(xlab);
    chart.appendChild(xrow);
    wrap.appendChild(chart);

    var tw = make("div", "sqv-table-wrap");
    var table = make("table", "sqv-table");
    table.setAttribute("aria-label", "Meter readings per turn");
    var thead = make("thead");
    var hr = make("tr");
    ["Turn", "Context", "Input", "Output", "Cached", "Cost", "Elapsed"].forEach(function (h) {
      var th = make("th", "", h);
      th.setAttribute("scope", "col");
      hr.appendChild(th);
    });
    thead.appendChild(hr);
    table.appendChild(thead);
    var tbody = make("tbody");
    readings.forEach(function (r) {
      var tr = make("tr", r.turn !== null && r.turn === curTurn ? "is-sel" : "");
      var cells = [
        r.turn === null ? "—" : "turn " + pad2(r.turn),
        numOrDash(r.ev.context),
        numOrDash(r.ev.input),
        numOrDash(r.ev.output),
        numOrDash(r.ev.cached),
        fmtCost(num(r.ev.cost)),
        fmtSecs(num(r.ev.elapsed_s))
      ];
      cells.forEach(function (v) { tr.appendChild(make("td", "", v)); });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    tw.appendChild(table);
    wrap.appendChild(tw);
    pane.appendChild(wrap);
  }

  function refreshDetail() {
    var panel = panels[state.tab];
    if (!panel) return;
    var render = state.tab === "harness" ? renderHarness : state.tab === "conversation" ? renderConversation : renderMeter;
    panel.textContent = "";
    var pane = make("div", "sqv-pane");
    try {
      render(pane);
    } catch (err) {
      pane = make("div", "sqv-pane");
      pane.appendChild(make("p", "sqv-empty", "This view could not be rendered for the selected event."));
    }
    panel.appendChild(pane);
  }

  function setTab(id) {
    if (!panels[id]) return;
    state.tab = id;
    TABS.forEach(function (t) {
      var b = tabButtons[t.id];
      if (!b) return;
      var on = t.id === id;
      b.setAttribute("aria-selected", on ? "true" : "false");
      b.setAttribute("tabindex", on ? "0" : "-1");
      panels[t.id].hidden = !on;
    });
    refreshDetail();
  }

  /* ---------- playback ---------- */

  function updateRowStates() {
    for (var i = 0; i < total; i++) {
      var row = rowEls[i];
      if (!row) continue;
      var cl = row.classList;
      cl.toggle("is-current", i === state.current);
      cl.toggle("is-future", i > state.current);
    }
  }

  function updateBar() {
    if (!total) return;
    posNumEl.textContent = fmtInt(state.current + 1);
    var ev = events[state.current] || {};
    var t = typeof ev.type === "string" && ev.type ? ev.type : "event";
    var tn = num(ev.turn);
    posLabelEl.textContent = clip(t + (tn !== null && tn > 0 ? " · turn " + pad2(tn) : ""), 20);
    posLabelEl.title = t;
    progressFill.style.width = total > 1 ? ((state.current / (total - 1)) * 100).toFixed(2) + "%" : "100%";

    playIcoWrap.textContent = "";
    if (state.playing) {
      playIcoWrap.appendChild(icon("pause"));
      playLabel.textContent = "Pause";
      playBtn.setAttribute("aria-label", "Pause playback");
    } else if (state.current >= total - 1) {
      playIcoWrap.appendChild(icon("play"));
      playLabel.textContent = "Replay";
      playBtn.setAttribute("aria-label", "Replay the trace from the start");
    } else {
      playIcoWrap.appendChild(icon("play"));
      playLabel.textContent = "Play";
      playBtn.setAttribute("aria-label", "Play the trace");
    }
    if (prevBtnEl) prevBtnEl.disabled = state.current <= 0;
    if (nextBtnEl) nextBtnEl.disabled = state.current >= total - 1;
  }

  function ensureRowVisible(i) {
    var row = rowEls[i];
    if (!row || !timelineEl) return;
    var rr = row.getBoundingClientRect();
    var cr = timelineEl.getBoundingClientRect();
    if (!cr.height) return;
    var topMargin = 44; // sticky turn header
    if (rr.top < cr.top + topMargin) {
      timelineEl.scrollTop -= (cr.top + topMargin - rr.top);
    } else if (rr.bottom > cr.bottom - 8) {
      timelineEl.scrollTop += (rr.bottom - (cr.bottom - 8));
    }
  }

  function setCurrent(i, opts) {
    if (!total) return;
    i = Math.max(0, Math.min(total - 1, i));
    state.current = i;
    updateRowStates();
    updateBar();
    refreshDetail();
    if (!opts || opts.scroll !== false) ensureRowVisible(i);
  }

  function goTo(i, userDriven) {
    if (!total) return;
    if (userDriven) pause();
    i = Math.max(0, Math.min(total - 1, i));
    var ev = events[i];
    if (userDriven && ev && isFileEdit(ev)) state.pinnedFile = false;
    setCurrent(i);
  }

  function play() {
    if (!total || state.playing) return;
    state.playing = true;
    updateBar();
    state.timer = window.setTimeout(stepTick, STEP_MS);
  }

  function playFromStart() {
    if (!total) return;
    pause();
    state.pinnedFile = false;
    setCurrent(0);
    play();
  }

  function stepTick() {
    state.timer = null;
    if (!state.playing) return;
    if (state.current >= total - 1) { pause(); return; }
    setCurrent(state.current + 1);
    if (state.current >= total - 1) { pause(); return; }
    state.timer = window.setTimeout(stepTick, STEP_MS);
  }

  function pause() {
    state.playing = false;
    if (state.timer !== null) {
      window.clearTimeout(state.timer);
      state.timer = null;
    }
    if (playBtn) updateBar();
  }

  function togglePlay() {
    if (!total) return;
    if (state.playing) {
      pause();
      return;
    }
    if (state.current >= total - 1) {
      state.pinnedFile = false;
      setCurrent(0);
    }
    play();
  }

  /* ---------- wiring ---------- */

  function onTimelineClick(event) {
    var t = event.target;
    if (!t || !t.closest) return;
    if (t.closest(".sqv-toggle")) return;
    var row = t.closest(".sqv-ev");
    if (row) {
      goTo(parseInt(row.getAttribute("data-i"), 10), true);
      return;
    }
    var th = t.closest(".sqv-turn-head");
    if (th) goTo(parseInt(th.getAttribute("data-index"), 10), true);
  }

  function onTimelineKeydown(event) {
    if (event.key !== "Enter") return;
    var t = event.target;
    if (!t || !t.closest) return;
    if (t.closest(".sqv-toggle")) return;
    var row = t.closest(".sqv-ev");
    if (row && row === t) {
      event.preventDefault();
      event.stopPropagation();
      goTo(parseInt(row.getAttribute("data-i"), 10), true);
      return;
    }
    var th = t.closest(".sqv-turn-head");
    if (th && th === t) {
      event.preventDefault();
      event.stopPropagation();
      goTo(parseInt(th.getAttribute("data-index"), 10), true);
    }
  }

  function focusCurrentRow() {
    var row = rowEls[state.current];
    if (!row) return;
    try { row.focus({ preventScroll: true }); } catch (err) { try { row.focus(); } catch (err2) { /* ignore */ } }
  }

  function onDocumentKeydown(event) {
    if (!total || event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) return;
    var t = event.target || {};
    var tag = t.tagName ? String(t.tagName).toLowerCase() : "";
    if (tag === "input" || tag === "textarea" || tag === "select" || t.isContentEditable) return;
    if (t.closest && t.closest(".sqv-tab")) return;
    if (event.key === "ArrowRight") {
      event.preventDefault();
      goTo(state.current + 1, true);
      focusCurrentRow();
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      goTo(state.current - 1, true);
      focusCurrentRow();
    } else if (event.key === "Home") {
      event.preventDefault();
      goTo(0, true);
      focusCurrentRow();
    } else if (event.key === "End") {
      event.preventDefault();
      goTo(total - 1, true);
      focusCurrentRow();
    } else if (event.key === " " || event.key === "Spacebar") {
      if (tag === "button" || (t.closest && t.closest("button"))) return;
      event.preventDefault();
      togglePlay();
    }
  }

  /* ---------- init ---------- */

  buildShell();
  if (!total) return;

  if (reduceMotion) root.classList.add("sqv-reduced");

  timelineEl.addEventListener("click", onTimelineClick);
  timelineEl.addEventListener("keydown", onTimelineKeydown);
  document.addEventListener("keydown", onDocumentKeydown);

  // Small public hooks for the landing page ("Play the trace").
  root.sqPlayFromStart = playFromStart;
  root.sqPlay = play;
  root.sqPause = pause;
  root.sqGoTo = function (i) { goTo(i, true); };
  root.sqSetTab = setTab;

  setCurrent(state.current, { scroll: false });
})();

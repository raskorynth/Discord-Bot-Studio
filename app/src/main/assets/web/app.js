"use strict";
const $ = (s) => document.querySelector(s);
const view = $("#view");
const pending = new Map();
let sequence = 0, tab = "dashboard", project = "", state = { projects: [], slots: [] };
const ICONS = {
  dashboard: '<rect x="4" y="4" width="6" height="7" rx="1"/><rect x="14" y="4" width="6" height="4" rx="1"/><rect x="4" y="15" width="6" height="5" rx="1"/><rect x="14" y="12" width="6" height="8" rx="1"/>',
  editor: '<path d="M8 7l-5 5 5 5M16 7l5 5-5 5M14 5l-4 14"/>',
  modules: '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9"/>',
  console: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M13 15h4"/>',
  rpc: '<path d="M12 12h.01M8.5 15.5a5 5 0 010-7M15.5 8.5a5 5 0 010 7M5.6 18.4a9 9 0 010-12.8M18.4 5.6a9 9 0 010 12.8"/>',
  settings: '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
  more: '<path d="M5 12h.01M12 12h.01M19 12h.01"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  zip: '<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>',
};
/** Only for the fixed icon strings above, never for user text. */
const icon = (name) => {
  const holder = document.createElement("span");
  holder.className = "ico";
  holder.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[name]}</svg>`;
  return holder;
};
let editor = null, openPath = "", saveTimer = 0, dirty = false, rpcMode = "bot", poll = 0;

try { project = localStorage.getItem("project") || ""; tab = localStorage.getItem("tab") || tab; } catch (_) {}
const remember = () => { try { localStorage.setItem("project", project); localStorage.setItem("tab", tab); } catch (_) {} };

window.__reply = (id, reply) => {
  const p = pending.get(id);
  pending.delete(id);
  if (p) "error" in reply ? p.reject(new Error(reply.error)) : p.resolve(reply.ok);
};
function call(method, args = {}) {
  return new Promise((resolve, reject) => {
    pending.set(++sequence, { resolve, reject });
    Native.call(sequence, method, JSON.stringify({ project, ...args }));
  });
}
let toastTimer;
function toast(message) {
  $("#toast").textContent = message;
  $("#toast").className = "on";
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => ($("#toast").className = ""), 3500);
}
const guard = (fn) => async (...args) => { try { await fn(...args); } catch (e) { toast(e.message); } };

/** Element builder. Text is always inserted as text, never as HTML. */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), guard(value));
    else if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat(Infinity).filter((c) => c !== null && c !== false && c !== undefined));
  return node;
}
function button(text, onclick, cls = "", glyph = "") {
  const node = el("button", { className: cls }, glyph ? icon(glyph) : null, text);
  node.addEventListener("click", guard(async () => {
    if (node.classList.contains("busy")) return;
    // A spinner appears only if the action really takes a moment.
    const spinner = setTimeout(() => node.classList.add("busy"), 150);
    try { await onclick(); } finally { clearTimeout(spinner); node.classList.remove("busy"); }
  }));
  return node;
}
const card = (...children) => el("div", { className: "card" }, ...children);
const options = (list, selected) => list.map((v) => {
  const [value, text] = Array.isArray(v) ? v : [v, v];
  return el("option", { value, textContent: text, selected: value === selected });
});
function field(label, value, props = {}) {
  const input = el(props.rows ? "textarea" : "input", { ...props });
  input.value = value ?? "";
  return { input, nodes: [el("label", {}, label), input] };
}

function dialog(title, body, actions) {
  const box = $("#modal");
  const close = () => { box.className = ""; box.replaceChildren(); };
  box.replaceChildren(card(el("h3", {}, title), body,
    el("div", { className: "row" }, button("Cancel", close),
      actions.map(([text, run, cls]) => button(text, async () => { await run(); close(); }, cls || "primary")))));
  box.className = "on";
}
function ask(title, value, done) {
  const f = field("", value, { autocapitalize: "off" });
  dialog(title, el("div", {}, f.input), [["OK", async () => { if (f.input.value.trim()) await done(f.input.value.trim()); }]]);
}
const confirmThen = (title, text, done) => dialog(title, el("p", {}, text), [["Delete", done, "danger"]]);

const needProject = () => card(el("h3", {}, "No project yet"), el("p", {}, "Create a bot project to begin."),
  el("div", { className: "actions" }, button("New project", newProject, "primary", "plus"), button("Import ZIP", () => call("importZip"), "", "zip")));
function newProject() {
  ask("Project name", "", async (name) => { await call("create", { name }); project = name; await refresh(); render(); });
}
const slotOf = (name) => state.slots.find((s) => s.project === name) || { state: "stopped" };
const running = (s) => ["starting", "online", "reloading", "waiting"].includes(s.state);

async function refresh() {
  state = await call("state");
  if (!state.projects.includes(project)) project = state.projects[0] || "";
  $("#project").replaceChildren(...options(state.projects, project));
  $("#project").hidden = !state.projects.length;
  $("#android").textContent = "Android " + (state.android || "?");
  remember();
}

/* Dashboard */
function makeTile(caption, before, after, segments) {
  const value = el("span", { className: "num", textContent: "0" });
  const bars = Array.from({ length: segments }, () => el("i"));
  bars.forEach((bar, i) => bar.style.setProperty("--i", i));
  const node = el("div", { className: "tile" }, el("small", {}, caption), el("b", {}, before, value, after),
    el("div", { className: "meter", "aria-hidden": "true" }, bars));
  const set = (number, lit) => {
    if (value.textContent !== String(number)) {
      value.textContent = number;
      value.classList.remove("tick");
      void value.offsetWidth;
      value.classList.add("tick");
    }
    bars.forEach((bar, i) => bar.classList.toggle("on", i < lit));
  };
  return { node, set };
}
const tiles = [makeTile("Slots", "", "/3 bots running", 3), makeTile("Processor", "CPU ", "%", 5), makeTile("RAM in use", "Memory ", " MB", 5)];
const telemetry = el("section", { className: "tele", "aria-label": "Telemetry" }, tiles.map((t) => t.node));
let drawn = "", cards = new Map();

const STEPS = [["Create a project", "Start from the Python template"], ["Save your token", "Settings → DISCORD_TOKEN"],
  ["Add modules", "15 ready-made to edit"], ["Press Start", "Then try /ping in your server"]];

function projectCard(name) {
  const s = slotOf(name), on = running(s);
  const act = (method) => async () => { await call(method, { project: name }); await tick(); };
  const cpu = el("span"), mem = el("span"), up = el("span");
  const node = el("div", { className: `card bot ${s.state}` },
    el("div", { className: "spread" }, el("h3", {}, name), el("span", { className: "badge " + s.state }, el("i", { className: "dot" }), s.state)),
    el("p", {}, s.user && s.state === "online" ? `${s.user} · ${s.guilds} server(s)` : s.message || "Not running"),
    el("div", { className: "nums" }, el("div", {}, el("small", {}, "CPU"), cpu), el("div", {}, el("small", {}, "Memory"), mem),
      el("div", {}, el("small", {}, "Uptime"), up)),
    el("div", { className: "actions" }, on
      ? [button("Stop", act("stop"), "danger"), button("Restart", act("restart")), s.state === "online" ? button("Reload", act("reload")) : null]
      : [button("Start", act("start"), "primary"), button("Edit code", async () => { project = name; openPath = ""; await go("editor"); })]),
    el("div", { className: "actions quiet" },
      button("Logs", () => { project = name; return go("console"); }),
      button("Export", () => call("export", { project: name })),
      button("Delete", () => confirmThen("Delete " + name + "?", "Files, data and saved secrets are removed.",
        async () => { await call("delete", { project: name }); await refresh(); await render(); }), "danger")));
  const update = () => {
    const now = slotOf(name), live = running(now);
    cpu.textContent = (live ? now.cpu || 0 : 0) + "%";
    mem.textContent = (live ? now.mem || 0 : 0) + " MB";
    up.textContent = (live && now.since ? Math.max(0, Math.floor((state.now - now.since) / 60)) : 0) + " min";
  };
  return { node, update };
}

function dashboard() {
  const active = state.slots.filter(running);
  const sum = (key) => active.reduce((n, s) => n + (s[key] || 0), 0);
  // Rebuild only when something structural changes, so presses and the pulse are not interrupted.
  const key = JSON.stringify([state.projects, state.projects.map((n) => {
    const s = slotOf(n);
    return [s.state, s.message, s.user, s.guilds];
  })]);
  if (!telemetry.isConnected || key !== drawn) {
    drawn = key;
    cards = new Map(state.projects.map((name) => [name, projectCard(name)]));
    view.replaceChildren(telemetry, ...(state.projects.length
      ? [el("p", { className: "section" }, "Projects"), ...[...cards.values()].map((c) => c.node),
        el("div", { className: "actions" }, button("New project", newProject, "primary", "plus"),
          button("Import ZIP", () => call("importZip"), "", "zip"))]
      : [needProject(), el("p", { className: "section" }, "From zero to online"),
        el("ol", { className: "steps" }, STEPS.map(([title, hint], i) => el("li", {}, el("em", {}, i + 1), el("div", {}, title, el("span", {}, hint))))),
        el("aside", { className: "tip" }, el("b", {}, "Keep bots online"),
          el("p", {}, "Android can stop background work. Allow unrestricted battery in Settings."))]));
    void telemetry.offsetWidth;
  }
  cards.forEach((c) => c.update());
  tiles[0].set(active.length, active.length);
  tiles[1].set(sum("cpu"), Math.min(5, Math.ceil(sum("cpu") / 20)));
  tiles[2].set(sum("mem"), Math.min(5, Math.ceil(sum("mem") / 100)));
}

/* Editor */
async function save() {
  clearTimeout(saveTimer);
  if (!editor || !dirty) return;
  dirty = false;
  const path = openPath, content = editor.text();
  await call("write", { path, content });
  if (path.endsWith(".py")) {
    const result = await call("check", { path, code: content });
    if (editor && openPath === path) editor.showError(result ? JSON.parse(result) : null);
  }
}
function changed() {
  dirty = true;
  clearTimeout(saveTimer);
  saveTimer = setTimeout(guard(save), 900);
}
async function code() {
  if (!project) return view.replaceChildren(needProject());
  const files = (await call("files")).filter((f) => !f.dir).map((f) => f.path);
  if (!files.includes(openPath)) openPath = files.includes("main.py") ? "main.py" : files[0] || "";
  const picker = el("select", { onchange: async () => { await save(); openPath = picker.value; await code(); } }, options(files, openPath));
  const host = el("div", { id: "editor" });
  const reopen = async (path) => { openPath = path; await code(); };
  const bar = el("div", { className: "bar" }, picker,
    button("Save", async () => { dirty = true; await save(); toast("Saved"); }, "primary"),
    button("New", () => ask("New file (end with / for a folder)", "", async (name) => {
      await save();
      await call("newFile", { path: name, dir: name.endsWith("/") });
      await reopen(name);
    })),
    button("Import", () => call("importFile")),
    button("Rename", () => ask("Rename or move to", openPath, async (to) => {
      await save(); await call("rename", { path: openPath, to }); await reopen(to);
    })),
    button("Delete", () => confirmThen("Delete file?", openPath, async () => {
      clearTimeout(saveTimer); dirty = false;
      await call("remove", { path: openPath }); await reopen("");
    }), "danger"));
  const keys = [["⇥", () => editor.command("indent")], ["⇤", () => editor.command("dedent")], ["↶", () => editor.command("undo")],
    ["↷", () => editor.command("redo")], ["◇", () => editor.command("complete")],
    ...[[":", ":"], ["()", "()", 1], ["[]", "[]", 1], ["{}", "{}", 1], ['""', '""', 1], ["=", " = "], ["_", "_"], [".", "."], ["#", "# "]]
      .map(([label, text, back]) => [label, () => editor.insert(text, back)])];
  const content = openPath ? await call("read", { path: openPath }) : "";
  if (tab !== "editor") return;
  editor?.destroy();
  view.replaceChildren(bar, host, el("div", { className: "bar keys" }, keys.map(([label, run]) => button(label, run))));
  editor = openPath ? createEditor(host, content, openPath.endsWith(".py"), changed) : null;
}

/* Modules */
async function modules() {
  if (!project) return view.replaceChildren(needProject());
  const [catalog, files, config] = [await call("catalog"), await call("files"), await call("config")];
  const installed = new Set(files.map((f) => f.path));
  view.replaceChildren(
    el("p", { style: "margin-bottom:12px" }, "Add modules, then Reload or Restart the bot. The code is yours to edit."),
    ...catalog.map((m) => {
      const path = `modules/${m.id}.py`, on = installed.has(path);
      return card(el("div", { className: "spread" }, el("h3", {}, m.name), on ? el("span", { className: "badge online" }, "added") : null),
        el("p", {}, m.description),
        el("div", { className: "row" }, on
          ? [button("Settings", () => moduleSettings(m, config)), button("Edit code", () => { openPath = path; go("editor"); }),
             button("Remove", () => confirmThen("Remove " + m.name + "?", "This deletes the module file, including your edits.",
               async () => { await call("removeModule", { id: m.id }); await modules(); }), "danger")]
          : button("Add", async () => { await call("addModule", { id: m.id }); await modules(); toast(m.name + " added"); }, "primary")));
    }));
}
function moduleSettings(module, config) {
  if (!module.settings.length) return toast("This module has no settings.");
  const current = config.modules?.[module.id] || {};
  const inputs = module.settings.map((s) => {
    const value = current[s.key] ?? s.default;
    if (typeof s.default === "boolean") {
      const box = el("input", { type: "checkbox", checked: value });
      return { s, nodes: [el("label", {}, box, s.label)], read: () => box.checked };
    }
    const list = Array.isArray(s.default), number = typeof s.default === "number";
    const f = field(s.label, list ? value.join("\n") : value, list ? { rows: 4 } : number ? { type: "number" } : {});
    return { s, nodes: f.nodes, read: () => list ? f.input.value.split("\n").map((x) => x.trim()).filter(Boolean)
      : number ? Number(f.input.value) || 0 : f.input.value };
  });
  dialog(module.name, el("div", {}, inputs.map((i) => i.nodes)), [["Save", async () => {
    const fresh = await call("config");
    fresh.modules = fresh.modules || {};
    fresh.modules[module.id] = Object.fromEntries(inputs.map((i) => [i.s.key, i.read()]));
    await call("saveConfig", { config: fresh });
    config.modules = fresh.modules;
    toast("Saved");
  }]]);
}

/* RPC studio */
async function rpc() {
  if (!project) return view.replaceChildren(needProject());
  const config = await call("config");
  const body = el("div");
  const tabs = el("div", { className: "tabs" }, [["bot", "Bot presence"], ["user", "Personal RPC"]].map(([id, text]) =>
    button(text, () => { rpcMode = id; return rpc(); }, rpcMode === id ? "on" : "")));
  view.replaceChildren(tabs, body);
  rpcMode === "bot" ? botPresence(body, config) : userPresence(body, config);
}
function botPresence(body, config) {
  const p = { type: "playing", status: "online", text: "", state: "", url: "", ...config.presence };
  const type = el("select", {}, options(["playing", "listening", "watching", "competing", "streaming", "custom"], p.type));
  const status = el("select", {}, options([["online", "Online"], ["idle", "Idle"], ["dnd", "Do not disturb"], ["invisible", "Invisible"]], p.status));
  const text = field("Main status text", p.text, { maxLength: 128 });
  const second = field("Secondary text (not shown by every Discord client)", p.state, { maxLength: 128 });
  const url = field("Stream URL (Twitch or YouTube, streaming only)", p.url);
  const preview = el("div", { className: "card" });
  const read = () => ({ type: type.value, status: status.value, text: text.input.value, state: second.input.value, url: url.input.value });
  const draw = () => {
    const v = read();
    const color = { online: "#22c55e", idle: "#f59e0b", dnd: "#ef4444", invisible: "#747f8d" }[v.status];
    const prefix = { playing: "Playing ", listening: "Listening to ", watching: "Watching ", competing: "Competing in ", streaming: "Streaming ", custom: "" }[v.type];
    preview.replaceChildren(el("div", { className: "dim" }, "PREVIEW"), el("div", { className: "activity" },
      el("div", { className: "avatar" }, el("i", { style: "background:" + color })),
      el("div", {}, el("b", {}, project), el("p", {}, v.text ? prefix + v.text : "No activity"),
        v.state && v.type !== "custom" ? el("p", {}, v.state) : null)));
  };
  [type, status, text.input, second.input, url.input].forEach((i) => i.addEventListener("input", draw));
  body.append(card(el("p", {}, "Set through the official Bot API. Bots can't show images, buttons or timers: Discord ignores them.")),
    preview, card(el("label", {}, "Activity type"), type, el("label", {}, "Online status"), status, text.nodes, second.nodes, url.nodes,
      el("div", { className: "row" }, button("Apply", async () => {
        const fresh = await call("config");
        fresh.presence = read();
        await call("saveConfig", { config: fresh, presence: true });
        toast(slotOf(project).state === "online" ? "Sent to the running bot" : "Saved. Applies when the bot starts.");
      }, "primary"))));
  draw();
}
function userPresence(body, config) {
  const p = { app_id: "", details: "", state: "", large_image: "", large_text: "", small_image: "", small_text: "",
    button1: "", url1: "", button2: "", url2: "", timer: "none", layout: "full", ...config.rich_presence };
  const labels = { app_id: "Application ID", details: "Main text", state: "Secondary text", large_image: "Large image (asset key or https URL)",
    large_text: "Large image hover text", small_image: "Small image (asset key or https URL)", small_text: "Small image hover text",
    button1: "Button 1 label", url1: "Button 1 URL", button2: "Button 2 label", url2: "Button 2 URL" };
  const fields = Object.entries(labels).map(([key, label]) => ({ key, ...field(label, p[key]) }));
  const timer = el("select", {}, options([["none", "No timer"], ["elapsed", "Elapsed time"], ["remaining", "1 hour countdown"]], p.timer));
  const layout = el("select", {}, options([["full", "Profile card"], ["compact", "Compact (member list)"]], p.layout));
  const preview = el("div", { className: "card" });
  const read = () => ({ ...Object.fromEntries(fields.map((f) => [f.key, f.input.value.trim()])), timer: timer.value, layout: layout.value });
  const draw = () => {
    const v = read();
    const image = (name) => name ? name.replace(/^https:\/\//, "").slice(0, 18) : "image";
    preview.replaceChildren(el("div", { className: "dim" }, "PREVIEW (approximate, images not loaded)"),
      v.layout === "compact" ? el("p", {}, "Playing " + (v.details || "your app")) : el("div", {},
        el("div", { className: "activity" },
          el("div", { className: "art", title: v.large_text }, image(v.large_image), v.small_image ? el("i", { title: v.small_text }, v.small_image.slice(0, 3)) : null),
          el("div", {}, el("b", {}, v.details || "Main text"), el("p", {}, v.state || "Secondary text"),
            v.timer !== "none" ? el("p", {}, v.timer === "elapsed" ? "00:00 elapsed" : "60:00 left") : null)),
        el("div", { className: "row" }, [v.button1, v.button2].filter(Boolean).map((t) => el("button", {}, t)))));
  };
  const script = (v) => {
    const q = JSON.stringify;
    const args = ["details", "state", "large_image", "large_text", "small_image", "small_text"].filter((k) => v[k]).map((k) => `${k}=${q(v[k])}`);
    const buttons = [[v.button1, v.url1], [v.button2, v.url2]].filter(([a, b]) => a && b).map(([label, url]) => `{"label": ${q(label)}, "url": ${q(url)}}`);
    if (buttons.length) args.push(`buttons=[${buttons.join(", ")}]`);
    if (v.timer === "elapsed") args.push("start=int(time.time())");
    if (v.timer === "remaining") args.push("end=int(time.time()) + 3600");
    return `# Run on a COMPUTER with the Discord desktop app open: pip install pypresence\nimport time\nfrom pypresence import Presence\n\nrpc = Presence(${q(v.app_id)})\nrpc.connect()\nrpc.update(${args.join(", ")})\nwhile True:\n    time.sleep(15)\n`;
  };
  [...fields.map((f) => f.input), timer, layout].forEach((i) => i.addEventListener("input", draw));
  const persist = async () => { const fresh = await call("config"); fresh.rich_presence = read(); await call("saveConfig", { config: fresh }); };
  body.append(
    el("div", { className: "card warn" }, el("h3", {}, "Design and export only"),
      el("p", {}, "This version does not include the Discord Social SDK, so it cannot apply personal Rich Presence on your phone. You can design it here and export a script to run on a computer. A bot token cannot change your personal presence.")),
    preview, card(fields.map((f) => f.nodes), el("label", {}, "Timestamps"), timer, el("label", {}, "Layout"), layout,
      el("div", { className: "row" }, button("Save design", async () => { await persist(); toast("Saved"); }, "primary"),
        button("Export desktop script", async () => { await persist(); await call("saveText", { name: "rich_presence.py", content: script(read()) }); }))));
  draw();
}

/* Console */
function console_() {
  if (!project) return view.replaceChildren(needProject());
  const log = el("pre", { className: "log", id: "log" });
  const input = el("input", { placeholder: "pip install …, python file.py, help", autocapitalize: "off", autocomplete: "off" });
  const run = async () => {
    const command = input.value.trim();
    if (!command) return;
    input.value = "";
    await call("exec", { command });
  };
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") guard(run)(); });
  const s = slotOf(project), act = (m) => async () => { await call(m); await refresh(); };
  view.replaceChildren(
    el("div", { className: "bar" }, button("Start", act("start"), "primary"), button("Stop", act("stop"), "danger"),
      button("Restart", act("restart")), button("Reload", act("reload")), button("Clear", async () => { await call("clearLog"); await readLog(); }),
      button("Kill command", () => call("killTerminal"))),
    log, el("div", { className: "console-input" }, input, button("Run", run, "primary")));
  readLog();
}
async function readLog() {
  const text = await call("log");
  const log = $("#log");
  if (!log || log.textContent === text) return;
  const bottom = log.scrollHeight - log.scrollTop - log.clientHeight < 40 || !log.textContent;
  log.textContent = text;
  if (bottom) log.scrollTop = log.scrollHeight;
}

/* Settings */
async function settings() {
  const phone = card(el("h3", {}, "Keep bots running"),
    el("p", {}, state.unrestricted ? "Battery optimization is off for this app. Good."
      : "Android may pause your bots. Allow unrestricted battery use."),
    el("div", { className: "row" }, button("Allow notifications", () => call("notifications")),
      state.unrestricted ? null : button("Unrestrict battery", () => call("battery"), "primary")),
    el("p", { style: "margin-top:8px" }, "Some brands (Xiaomi, Oppo, Vivo, Huawei, Samsung) also need Autostart or 'Never sleeping apps' turned on in system settings."));
  if (!project) return view.replaceChildren(needProject(), phone);
  const [names, config] = [await call("secrets"), await call("config")];
  const name = field("Name", names.includes("DISCORD_TOKEN") ? "" : "DISCORD_TOKEN", { autocapitalize: "characters" });
  const value = field("Value (hidden after saving)", "", { type: "password", autocomplete: "off" });
  const requirements = field("requirements.txt", await call("read", { path: "requirements.txt" }).catch(() => ""), { rows: 4, autocapitalize: "off" });
  const toggle = (label, checked, apply) => {
    const box = el("input", { type: "checkbox", checked, onchange: async () => {
      const fresh = await call("config"); apply(fresh, box.checked); await call("saveConfig", { config: fresh }); toast("Saved. Restart the bot.");
    } });
    return el("label", {}, box, label);
  };
  const intent = (key) => (c, v) => (c.intents = { ...c.intents, [key]: v });
  view.replaceChildren(
    card(el("h3", {}, "Secrets for " + project),
      el("p", {}, "Encrypted with the Android Keystore, never exported, masked in logs. Any code in your project can read them, so only run code you trust."),
      names.map((n) => el("div", { className: "row spread" }, el("span", {}, n + "  ••••••"),
        button("Remove", async () => { await call("deleteSecret", { name: n }); await settings(); }, "danger"))),
      name.nodes, value.nodes,
      el("div", { className: "row" }, button("Save secret", async () => {
        if (!value.input.value) return toast("Enter a value");
        await call("setSecret", { name: name.input.value, value: value.input.value });
        await settings(); toast("Secret saved");
      }, "primary"), button("Developer Portal", () => call("open", { url: "https://discord.com/developers/applications" })))),
    card(el("h3", {}, "Bot configuration"),
      toggle("Restart automatically after a crash", config.autoRestart !== false, (c, v) => (c.autoRestart = v)),
      toggle("Server Members intent", config.intents?.members !== false, intent("members")),
      toggle("Message Content intent", config.intents?.message_content !== false, intent("message_content")),
      el("p", {}, "Intents that are on must also be enabled in the Developer Portal.")),
    card(el("h3", {}, "Dependencies"), el("p", {}, "Only pure-Python packages can be added on the phone."), requirements.nodes,
      el("div", { className: "row" }, button("Save & install", async () => {
        await call("write", { path: "requirements.txt", content: requirements.input.value });
        await call("exec", { command: "pip install -r requirements.txt" });
        go("console");
      }, "primary"))),
    phone);
}

const pages = { dashboard: ["Dashboard", dashboard], editor: ["Editor", code], modules: ["Modules", modules],
  console: ["Console", console_], rpc: ["RPC Studio", rpc], settings: ["Settings", settings] };
const DOCK = ["dashboard", "editor", "modules", "console"], MORE = ["rpc", "settings"];

const pill = el("i", { className: "pill", "aria-hidden": "true" });
$("#nav").append(pill, ...DOCK.map((id) => el("button", { onclick: () => go(id), "data-tab": id }, icon(id), pages[id][0])));
const sheet = (open) => {
  $("#sheet").classList.toggle("open", open);
  $("#more").setAttribute("aria-expanded", open);
};
$("#more").append(icon("more"));
$("#more").addEventListener("click", () => sheet(true));
$("#sheet").addEventListener("click", (e) => { if (e.target.id === "sheet") sheet(false); });
$("#sheet div").append(...MORE.map((id) => el("button", { onclick: () => { sheet(false); return go(id); } }, icon(id), pages[id][0])));

function markTab() {
  const at = DOCK.indexOf(tab);
  pill.hidden = at < 0;
  if (at >= 0) pill.style.transform = `translateX(${at * 100}%)`;
  document.querySelectorAll("#nav button").forEach((b) => {
    const on = b.dataset.tab === tab;
    b.className = on ? "on" : "";
    on ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current");
  });
  $("#more").classList.toggle("on", MORE.includes(tab));
}

let shown = "";
const render = guard(async () => {
  if (!pages[tab]) tab = "dashboard";
  view.className = tab === "editor" || tab === "console" ? "full" : "";
  view.scrollTop = 0;
  markTab();
  await pages[tab][1]();
  // Entrance motion plays when the page changes, not on live refreshes.
  const entering = tab + ":" + state.projects.length;
  if (entering !== shown && !view.className) {
    [...view.children].slice(0, 8).forEach((child, i) => {
      child.style.setProperty("--i", i);
      child.classList.add("enter");
      child.addEventListener("animationend", (e) => { if (e.target === child) child.classList.remove("enter"); });
    });
  }
  shown = entering;
});
async function go(next) {
  if (tab === "editor") { await save(); editor?.destroy(); editor = null; }
  tab = next;
  remember();
  await refresh();
  await render();
}
const tick = guard(async () => {
  const before = JSON.stringify([state.projects, state.slots.map((s) => [s.state, s.cpu, s.mem, s.message])]);
  await refresh();
  if (tab === "console") await readLog();
  const after = JSON.stringify([state.projects, state.slots.map((s) => [s.state, s.cpu, s.mem, s.message])]);
  if (tab === "dashboard" && before !== after && !$("#modal").className) dashboard();
});

$("#project").addEventListener("change", guard(async (e) => {
  await save();
  project = e.target.value;
  openPath = "";
  remember();
  await render();
}));
window.onNative = guard(async (message) => { toast(message); await refresh(); await render(); });
window.onBack = () => {
  if ($("#sheet").classList.contains("open")) { sheet(false); return true; }
  if ($("#modal").className) { $("#modal").className = ""; return true; }
  if (tab !== "dashboard") { go("dashboard"); return true; }
  return false;
};
document.addEventListener("visibilitychange", () => { if (document.hidden) guard(save)(); });

guard(async () => { await refresh(); await render(); poll = setInterval(() => { if (!document.hidden) tick(); }, 1500); })();

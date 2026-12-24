"use strict";
const $ = (s) => document.querySelector(s),
  all = (s) => [...document.querySelectorAll(s)];
const symbols = {
  plus: "M12 5v14M5 12h14",
  up: "M12 20V4m-7 7 7-7 7 7",
  arrow: "m9 6 6 6-6 6",
  home: "M3 10 12 3l9 7v9a2 2 0 0 1-2 2h-5v-7h-4v7H5a2 2 0 0 1-2-2z",
  folder: "M3 6q0-2 2-2h5l2 3h7q2 0 2 2v9q0 2-2 2H5q-2 0-2-2zM3 10h18",
  check: "m5 12 4 4L19 6",
  task: "M20 12v6q0 3-3 3H6q-3 0-3-3V7q0-3 3-3h9M8 11l4 4 9-11",
  note: "M5 3h14q1 0 1 1v11l-6 6H5q-1 0-1-1V4q0-1 1-1ZM14 21v-6h6M8 8h8M8 12h5",
  review: "M4 20V5q0-2 2-2h12q2 0 2 2v16H6q-2 0-2-2t2-2h14M8 8h8M8 12h5",
  msg: "M4 19V8a6 6 0 0 1 6-6h4a7 7 0 0 1 7 7v3a7 7 0 0 1-7 7H9l-5 3zM9 10h.1m3.9 0h.1m3.9 0h.1",
  spark:
    "m12 3 2.3 6.7L21 12l-6.7 2.3L12 21l-2.3-6.7L3 12l6.7-2.3Z M19 2v5m-2.5-2.5h5",
  settings:
    "M4 6h8m4 0h4M4 12h2m4 0h10M4 18h9m4 0h3M16 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0ZM10 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0ZM17 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z",
  refresh: "M20 4v6h-6M4 20v-6h6M5 9a8 8 0 0 1 15 1M4 14a8 8 0 0 0 15 1",
  copy: "M10 9h9q2 0 2 2v8q0 2-2 2h-9q-2 0-2-2v-8q0-2 2-2ZM16 6V5q0-2-2-2H5q-2 0-2 2v9q0 2 2 2",
  menu: "M3 5h18M3 12h18M3 19h18",
  x: "M6 6l12 12M6 18 18 6",
  clock: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 6v6l4 2",
  tide: "M9 3h6M10 3v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3M7 15h10",
  atlas: "m3 8 9-5 9 5-9 5-9-5Zm0 5 9 5 9-5M3 17l9 5 9-5",
  orbit: "M4 20h16M6 17V8h12v9M3 8l9-5 9 5H3M10 11v6m4-6v6",
  save: "M4 4h13l3 3v13H4ZM8 4v6h8V4M8 20v-6h8v6",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
};
const ic = (k) =>
  `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${symbols[k] || symbols.folder}"/></svg>`;
const escapeMap = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};
const e = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => escapeMap[c]);
const renderIcons = () =>
  all("i[data-icon]").forEach((n) => (n.innerHTML = ic(n.dataset.icon)));
const pages = {
  home: "今天",
  folder: "项目",
  task: "待办",
  note: "笔记",
  review: "复盘",
  chat: "对话",
};
const colors = {
  atlas: ["#6354b9", "#efedff"],
  tide: ["#16786c", "#def2ec"],
  orbit: ["#ad6826", "#ffeed7"],
  stone: ["#576cb6", "#eaeffe"],
  berry: ["#a85570", "#fbe6ed"],
  sun: ["#a06732", "#f8ecd6"],
  aqua: ["#377581", "#ddf2f5"],
};
const color = (id) => {
  let [a, b] = colors[id] || ["#62657e", "#f0eff6"];
  return `--pc:${a};--pb:${b}`;
};
const proj = (id) => S.projects.find((x) => x.id === id),
  pname = (id) => proj(id)?.name || (id ? "未关联项目" : "个人");
const tag = (id, label) =>
  `<span class="tag" style="${color(id)}">${e(label || pname(id))}</span>`;
const projectIcon = (id) =>
  `<i class="projecticon" style="${color(id)}">${ic(id)}</i>`;
const options = (sel = "", label = "全部项目") =>
  `<option value="">${label}</option>` +
  S.projects
    .map(
      (x) =>
        `<option value="${x.id}" ${x.id === sel ? "selected" : ""}>${e(x.name)}</option>`,
    )
    .join("");
const empty = (k, title, detail = "") =>
  `<div class="empty"><i>${ic(k)}</i><strong>${e(title)}</strong><small>${e(detail)}</small></div>`;
const dateStr = (d) => (d ? d.slice(5, 10).replace("-", "月") + "日" : "");
const relative = (d) =>
  !d ? "" : d === S.today ? "今天" : d === offsetDay(-1) ? "昨天" : dateStr(d);
const offsetDay = (n) => {
  const d = new Date(S.today + "T12:00:00Z");
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
};
const navbtn = (id, label) =>
  `<button class="link" data-go="${id}">${label}${ic("arrow")}</button>`;
const title = (head, detail, action = "") =>
  `<div class="bar title"><div><h1>${head}</h1><p>${detail}</p></div>${action}</div>`;
const items = (k) => S.items.filter((x) => x.kind === k);
const find = (id) => S.items.find((i) => i.id === Number(id));
const pending = () =>
  items("task")
    .filter((i) => !i.done)
    .sort((a, b) => (a.due || "9999").localeCompare(b.due || "9999"));
let S,
  key,
  view = "home",
  tid = 0,
  turns = [],
  filter = "",
  keyword = "",
  tab = "open",
  pid = "",
  mode = "auto",
  busy = false,
  toastTimer;
const page = $("#page"),
  modal = $("#modal");
function toast(text) {
  const n = $("#toast");
  if (modal.open) {
    const m = $("#dialogError");
    if (m) {
      m.textContent = text;
      return;
    }
  }
  n.textContent = text;
  n.classList.add("on");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => n.classList.remove("on"), 3400);
}
async function api(path, body) {
  const response = await fetch(
    "/api/" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Atuan": key },
          body: JSON.stringify(body),
        },
  );
  const value = await response.json();
  if (!response.ok) throw Error(value.error || "本地请求失败");
  return value;
}
async function reload(force = false) {
  S = await api(force ? "refresh" : "state", force ? {} : undefined);
  key = S.key || key;
}
function status(model) {
  const s = $("#status");
  if (S.demo) {
    s.querySelector("span").textContent = "演示模式 · 临时数据";
    return;
  }
  s.classList.toggle("warm", model === "loading" || model === "busy");
  s.querySelector("span").textContent =
    {
      off: "本机运行",
      loading: "模型加载中",
      ready: "模型已就绪",
      busy: "模型生成中",
    }[model] || "本机运行";
}
function rail() {
  $("#me small").textContent = S.demo ? "演示工作区" : "本机工作区";

  document.title = pages[view] + " · 阿团工作台";
  const local = new Date(S.today + "T12:00:00");
  $("#date").textContent =
    `${local.getMonth() + 1}月${local.getDate()}日　星期${"日一二三四五六"[local.getDay()]}`;
  $("#crumb").textContent = pages[view];
  $("#nav").innerHTML = Object.entries(pages)
    .filter(([id]) => id !== "chat")
    .map(
      ([id, x]) =>
        `<button class="${view === id ? "active" : ""}" data-go="${id}">${ic(id)}${x}${id === "task" && pending().length ? `<span class="count">${pending().length}</span>` : ""}</button>`,
    )
    .join("");
  $("#threads").innerHTML =
    S.threads
      .map(
        (t) =>
          `<div class="thread ${t.id === tid && view === "chat" ? "active" : ""}"><button data-thread="${t.id}">${ic("msg")}<span title="${e(t.title)}">${e(t.title)}</span></button><button class="remove" aria-label="删除对话" data-forget="${t.id}">${ic("x")}</button></div>`,
      )
      .join("") || '<div class="threadhint">新对话会保存在这里</div>';
  status(S.model);
}
function taskRow(t) {
  return `<div class="itemline ${t.done ? "done" : ""}">
  <button class="check" data-toggle="${t.id}" title="${t.done ? "重新打开" : "标记完成"}" aria-label="${t.done ? "重新打开" : "标记完成"} ${e(t.title)}">${t.done ? ic("check") : ""}</button>
  <button class="grow" data-edit="${t.id}"><strong>${e(t.title)}</strong><small class="${t.due && t.due < S.today && !t.done ? "due" : ""}">${t.done ? "已完成 · " + relative(t.done.slice(0, 10)) : t.due ? relative(t.due) + (t.due < S.today ? " · 已过期" : "") : "未定日期"}</small></button>
  ${t.project ? tag(t.project) : ""}</div>`;
}
function projectRow(p) {
  const c = p.commits[0];
  return `<button class="projectline" data-project="${p.id}">${projectIcon(p.id)}<span class="grow"><strong class="cut">${e(p.name)}</strong><small class="cut">${e(c?.subject || "未找到本机仓库")}</small></span><span class="when">${relative(c?.date)}</span></button>`;
}
function tile(t) {
  return `<button class="box" data-edit="${t.id}"><div class="bar">${tag(t.project)}<small>${relative(t.updated.slice(0, 10))}</small></div><h3>${e(t.title)}</h3><p class="tilebody">${e(t.body)}</p></button>`;
}
function projectTile(p) {
  const c = p.commits[0];
  return `<button class="box" data-project="${p.id}"><div class="bar">${projectIcon(p.id)}<small>${p.available ? relative(c?.date) + " · " + p.commits.length + (p.commits.length === 60 ? "+" : "") + " 次提交" : "未连接"}</small></div>
 <h3>${e(p.name)}</h3><p class="tilebody">${e(p.description)}</p>
 <small class="tilebody">${e(p.branch)}${p.changed ? " · " + p.changed + " 个已跟踪文件有改动" : ""}</small></button>`;
}
function mountComposer(dest) {
  dest.append($("#composer").content.cloneNode(true));
  const form = dest.querySelector(".composer"),
    box = form.querySelector("textarea");
  form.project.innerHTML = options(pid);
  if (!S.ai) {
    mode = "fast";
    form.mode
      .querySelectorAll("option:not([value=fast])")
      .forEach((el) => el.remove());
    form.mode.disabled = true;
  }
  form.mode.value = mode;
  form.project.onchange = () => {
    pid = form.project.value;
  };
  form.mode.onchange = () => {
    mode = form.mode.value;
  };
  box.oninput = () => {
    box.style.height = "auto";
    box.style.height = Math.min(145, box.scrollHeight) + "px";
  };
  box.onkeydown = (ev) => {
    if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) {
      ev.preventDefault();
      form.requestSubmit();
    }
  };
  form.onsubmit = (ev) => {
    ev.preventDefault();
    if (box.value.trim()) ask(box.value.trim());
  };
  form.querySelector(".send").disabled = busy;
  renderIcons();
}
function home() {
  const today = pending().filter((i) => !i.due || i.due <= S.today);
  const n = S.projects.filter((p) =>
    p.commits.some((c) => c.date === S.today),
  ).length;
  const hour = new Date().getHours();
  const hello = S.demo
    ? "你好"
    : hour < 6
      ? "夜深了"
      : hour < 12
        ? "早上好"
        : hour < 14
          ? "中午好"
          : hour < 18
            ? "下午好"
            : "晚上好";
  const intro =
    (n
      ? `今天有 ${n} 个项目更新`
      : `已连接 ${S.projects.filter((p) => p.available).length} 个项目`) +
    (today.length ? `，还有 ${today.length} 件事待处理。` : "，暂无到期待办。");
  const prompts = [
    ["folder", "查项目进展", "最近一周有哪些项目更新和未提交改动？"],
    ["task", "安排明天", "帮我安排明天要做什么，优先处理到期事项"],
    ["note", "整理笔记", "按项目整理笔记并提取待办"],
    ["review", "写今日复盘", "写一份今日复盘"],
  ];
  page.innerHTML = `<section class="hero"><img src="desk.svg" alt=""><div class="welcome"><h1>${hello}，我是阿团</h1><p>${intro}</p></div>
 <div id="heroform"></div><div class="suggestions">${prompts.map(([icon, t, q]) => `<button data-ask="${e(q)}">${ic(icon)}${t}</button>`).join("")}</div></section>
 <div class="grid"><section class="box">
 <div class="bar"><h2>${ic("task")}今日待办 <small>${today.length}</small></h2>${navbtn("task", "查看全部")}</div>
 <form class="quickadd" id="quick">${ic("plus")}<input maxlength="180" aria-label="添加今日待办" placeholder="添加今日待办，回车保存"><button title="添加" aria-label="添加">${ic("up")}</button></form>
 ${today.slice(0, 4).map(taskRow).join("") || empty("check", "今天的清单是空的", "在上方写下想完成的第一件事")}
 </section>
 <section class="box"><div class="bar"><h2>${ic("folder")}项目动态</h2>${navbtn("folder", "查看全部")}</div>${S.projects.slice(0, 3).map(projectRow).join("") || empty("folder", "还没有连接项目", "复制示例配置到 data/projects.json，填写项目目录后重启。")}</section></div>
 <div class="bar spaced"><h2>最近笔记</h2><button class="link" data-create="note">${ic("plus")}新建笔记</button></div>
 <div class="tiles" style="margin-top:12px">${items("note").slice(0, 3).map(tile).join("") || `<button class="box" data-create="note"><div class="row">${ic("note")}<span class="muted">随手记下灵感、会议要点或项目决定…</span></div></button>`}</div>`;
  mountComposer($("#heroform"));
  $("#quick").onsubmit = async (ev) => {
    ev.preventDefault();
    const input = ev.target.querySelector("input");
    if (!input.value.trim() || input.disabled) return;
    input.disabled = true;
    try {
      await save({
        kind: "task",
        op: "create",
        title: input.value,
        due: S.today,
      });
      $("#quick input")?.focus();
    } catch (ex) {
      input.disabled = false;
      toast(ex.message);
    }
  };
}
function collection() {
  const labels = {
    folder: "来自本机 Git 仓库，只读取最近 60 条提交和已跟踪文件的状态。",
    task: "按截止日期排序，未设置日期的待办也会显示在今天。",
    note: "按项目收集想法。以「待办：」开头的行可由阿团提取为任务。",
    review: "从提交、完成的待办和笔记中整理进展。保存后可以继续编辑。",
  };
  const action =
    view === "folder"
      ? '<button class="outline" data-action="refresh">刷新项目</button>'
      : `<button class="primary" data-create="${view}">${ic("plus")}新建${pages[view]}</button>`;
  const review =
    view === "review"
      ? `<div class="newReview">${["今日", "本周", "上周", "本月"].map((s) => `<button data-ask="写一份${s}工作复盘" data-usefilter="yes">${ic("review")}${s}复盘</button>`).join("")}</div><div class="line"></div>`
      : "";
  page.innerHTML =
    title(pages[view], labels[view], action) +
    `<div class="controls"><input type="search" id="search" placeholder="搜索${pages[view]}…" value="${e(keyword)}">
 ${view !== "folder" ? `<select id="filter" aria-label="按项目筛选">${options(filter)}</select>` : ""}
 ${view === "task" ? `<select id="tab" aria-label="完成情况"><option value="open">待处理</option><option value="done">已完成</option><option value="all">全部状态</option></select>` : ""}
 ${view === "note" ? '<button class="soft" data-ask="按项目整理笔记并提取待办" data-usefilter="yes">整理笔记</button>' : ""}</div>` +
    review +
    '<div id="results"></div>';
  $("#search").oninput = (ev) => {
    keyword = ev.target.value;
    rows();
  };
  if ($("#filter"))
    $("#filter").onchange = (ev) => {
      filter = ev.target.value;
      rows();
    };
  if ($("#tab")) {
    $("#tab").value = tab;
    $("#tab").onchange = (ev) => {
      tab = ev.target.value;
      rows();
    };
  }
  rows();
}
function rows() {
  const out = $("#results"),
    word = keyword.toLowerCase().trim();
  const isProject = view === "folder";
  const matches = (isProject ? S.projects : items(view)).filter((t) => {
    if (isProject)
      return (
        t.name +
        " " +
        t.description +
        " " +
        t.commits.map((x) => x.subject).join(" ")
      )
        .toLowerCase()
        .includes(word);
    return (
      (!filter || filter === t.project) &&
      (view !== "task" || tab === "all" || (tab === "done") === !!t.done) &&
      (t.title + " " + t.body).toLowerCase().includes(word)
    );
  });
  if (view === "task")
    matches.sort(
      (a, b) =>
        Number(!!a.done) - Number(!!b.done) ||
        (a.due || "9999").localeCompare(b.due || "9999"),
    );
  out.className = view === "task" || !matches.length ? "box" : "tiles";
  out.innerHTML =
    matches
      .map(isProject ? projectTile : view === "task" ? taskRow : tile)
      .join("") ||
    empty(
      view,
      word || filter
        ? "当前条件没有匹配内容"
        : "这里还没有" +
            (view === "task" && tab === "done" ? "已完成的待办" : pages[view]),
      view === "review" ? "选择上方的时间范围即可起草" : "",
    );
}

function prose(text) {
  const inline = (t) =>
    e(t)
      .replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>")
      .replace(/\x60([^\x60\n]+)\x60/g, "<code>$1</code>")
      .replace(
        /\[(\d{1,2})\]/g,
        '<button data-cite="$1" class="cite">[$1]</button>',
      );
  return text
    .split("\n")
    .map((s) => {
      if (s.startsWith("#"))
        return `<h3>${inline(s.replace(/^#+\s*/, ""))}</h3>`;
      if (!s.trim() || s === "---") return "";
      return `<div>${inline(s.replace(/^- /, "• "))}</div>`;
    })
    .join("");
}
function sources(a) {
  if (!a.sources.length && !a.steps.length) return "";
  return `<details><summary>工具记录 · ${a.steps.length} 步${a.sources.length ? "　/　" + a.sources.length + " 条依据" : ""}</summary><p>${a.steps.map(e).join(" → ")}</p>
 ${a.sources.map((s, i) => `<article><b>[${i + 1}] ${e(s.label)}</b><p>${e(s.text)}</p>${s.url.startsWith("https://") ? `<a href="${e(s.url)}" target="_blank" rel="noopener noreferrer">打开来源 ↗</a>` : ""}</article>`).join("")}</details>`;
}
function proposal(t) {
  const actions = t.response.actions;
  if (!actions.length) return "";
  return `<div class="proposal">${actions.map((a, i) => `<p>${actions.length > 1 && t.status === "pending" ? `<input type="checkbox" aria-label="选择第 ${i + 1} 项" value="${i}" checked> ` : ""}<b>${a.op === "toggle" ? "完成" : "新增"}${pages[a.kind]}</b>　${tag(a.project)}　${e(a.due)}${t.status === "accepted" && t.response.selected && !t.response.selected.includes(i) ? " · 未选中" : ""}</p><p>${e(a.kind === "note" ? a.body : a.title)}</p>`).join('<div class="line"></div>')}
 ${t.status === "pending" ? `<div class="row"><button class="primary" data-yes="${t.id}">确认写入${actions.length > 1 ? "所选项" : ""}</button><button class="outline" data-no="${t.id}">取消</button></div>` : `<small>${t.status === "accepted" ? "已确认写入" : "已取消，未写入"}</small>`}</div>`;
}
function turn(t) {
  const a = t.response;
  return `<div class="bubble">${e(t.question)}</div><div class="msg" id="answer-${t.id}"><img src="cat.svg" alt=""><div>
 <div class="row"><h3>阿团</h3><small>${e(a.engine)}　${e(t.created.slice(11, 16))}</small></div>
 ${a.notice ? `<p class="notice">${e(a.notice)}</p>` : ""}
 <div class="prose">${prose(a.answer)}</div>
 ${proposal(t)}${sources(a)}
 <div class="actions"><button data-copy="${t.id}">${ic("copy")}复制</button>
 ${!a.actions.length || a.kind === "organize" ? `<button data-keep="${t.id}">${ic("save")}存为${a.kind === "review" ? "复盘" : "笔记"}</button>` : ""}
 ${a.kind === "review" ? `<button data-md="${t.id}">${ic("download")}导出</button>` : ""}
 ${a.kind === "review" && t.id === turns.at(-1)?.id ? `<button data-ask="将最近复盘中的建议转为待办">${ic("task")}提取待办</button>` : ""}
 ${S.ai && a.engine === "本地工具" && !["task", "note", "finish"].includes(a.kind) ? `<button data-deep="${t.id}">${ic("spark")}用模型整理</button>` : ""}
 </div></div></div>`;
}
function chat(waiting = "") {
  page.innerHTML = `<section class="dialogue">${turns.map(turn).join("") || (!waiting ? empty("msg", "想从哪件事开始？", "试试“看一下本周项目进展”，或“记笔记：下次测试要检查旧存档”。") : "")}
 ${waiting ? `<div class="bubble" id="lastq">${e(waiting)}</div><div class="msg"><img src="cat.svg" alt=""><div class="loading" id="waiting">正在查看本机资料…</div></div>` : ""}</section><div class="chatdock"></div>`;
  mountComposer($(".chatdock"));
  if (waiting) page.querySelector("textarea").disabled = true;
}
function render() {
  rail();
  page.className = view === "chat" ? "chat" : "";
  if (view === "home") home();
  else if (view === "chat") chat();
  else collection();
}
function follow() {
  requestAnimationFrame(() => {
    const last = $("#lastq") || all(".bubble").at(-1);
    if (last)
      window.scrollTo(0, last.getBoundingClientRect().top + scrollY - 85);
  });
}
function go(v) {
  if (busy) return toast("请稍等，当前问题正在处理。");
  view = v;
  tid = 0;
  turns = [];
  pid = "";
  filter = "";
  keyword = "";
  tab = "open";
  document.body.classList.remove("open");
  render();
  scrollTo(0, 0);
  if (v === "chat") page.querySelector("textarea").focus();
}
async function openThread(id) {
  const data = await api("thread", { id });
  tid = Number(id);
  turns = data.turns;
  view = "chat";
  const scope = turns.at(-1)?.response.scope;
  pid = scope?.length === 1 ? scope[0] : "";
  document.body.classList.remove("open");
  render();
  follow();
}
async function ask(question, forcedMode) {
  if (busy || !question.trim()) return;
  busy = true;
  if (view !== "chat") {
    tid = 0;
    turns = [];
  }
  view = "chat";
  page.className = "chat";
  rail();
  chat(question);
  follow();
  const update = async () => {
    try {
      const s = await api("status");
      if (!busy) return;
      status(s.model);
      if ($("#waiting"))
        $("#waiting").textContent =
          (s.stage || "准备工作区") +
          (s.model === "loading"
            ? " · 正在加载本机模型，首次可能需要一两分钟"
            : "…");
    } catch {}
  };
  const timer = setInterval(update, 1100);
  let failure = "";
  try {
    const result = await api("ask", {
      question,
      thread: tid,
      project: pid,
      mode: forcedMode || mode,
    });
    tid = result.thread;
    turns = result.turns;
    await reload();
  } catch (err) {
    failure = err.message;
  } finally {
    busy = false;
    clearInterval(timer);
    render();
    follow();
    if (failure) {
      page.querySelector("textarea").value = question;
      toast(failure);
    }
  }
}
function dialog(heading, body) {
  modal.innerHTML = `<div class="bar modalhead"><h2>${e(heading)}</h2><button aria-label="关闭" data-action="close">${ic("x")}</button></div>${body}<p class="danger" id="dialogError" role="alert"></p>`;
  if (!modal.open) modal.showModal();
}
function editor(kind, data = {}) {
  const task = kind === "task",
    review = kind === "review",
    id = data.id;
  const label = task ? "待办内容" : "标题";
  dialog(
    (id ? "编辑" : "新建") + pages[kind],
    `<form id="editor">
 <label>${label}<input required maxlength="180" name="title" placeholder="${task ? "要做什么？" : "给它起个标题"}" value="${e(data.title)}"></label>
 <label>所属项目<select name="project">${options(data.project ?? filter, "个人 · 不关联项目")}</select></label>
 ${task ? `<label>截止日期<input type="date" name="due" value="${e(data.due ?? S.today)}"></label>` : ""}
 <label>${task ? "备注（可选）" : review ? "复盘正文" : "笔记正文"}<textarea name="body" rows="${task ? 3 : review ? 13 : 8}" maxlength="30000" ${task ? "" : "required"} placeholder="${task ? "补充细节或链接…" : "写下要点，或使用「待办：」另起一行。"}">${e(data.body)}</textarea></label>
 <div class="row">${id ? `<button type="button" class="danger" data-remove="${id}">删除</button>` : ""}
 <span class="spacer"></span>${!task ? `<button type="button" data-action="export">${ic("download")}导出</button>` : ""}
 <button class="primary" type="submit">保存${pages[kind]}</button></div></form>`,
  );
  const form = $("#editor");
  form.querySelector("input").focus();
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    const btn = form.querySelector("[type=submit]");
    btn.disabled = true;
    try {
      await save({
        op: id ? "edit" : "create",
        kind,
        id,
        updated: data.updated,
        ...Object.fromEntries(new FormData(form)),
      });
    } catch (err) {
      toast(err.message);
      btn.disabled = false;
    }
  };
}
async function save(payload) {
  await api("record", payload);
  modal.close();
  await reload();
  render();
  toast(
    payload.op === "delete"
      ? "已删除"
      : payload.op === "toggle"
        ? "已更新清单"
        : "已保存到本机",
  );
}
function confirmAction(heading, text, onConfirm) {
  dialog(
    heading,
    `<p>${e(text)}</p><div class="row spaced"><span class="spacer"></span><button data-action="close">取消</button><button id="confirm" class="primary">确认删除</button></div>`,
  );
  $("#confirm").onclick = async () => {
    try {
      await onConfirm();
      modal.close();
    } catch (ex) {
      toast(ex.message);
    }
  };
}
function showProject(id) {
  const p = proj(id);
  dialog(
    p.name,
    `<p>${e(p.description)}</p>
 <p class="muted">${e(p.branch)} · ${p.changed == null ? "当前工作区状态不可用" : p.changed ? "已跟踪文件中有 " + p.changed + " 个未提交改动" : "已跟踪文件无改动"}</p>
 <div class="row spaced"><button data-focus="${id}" class="primary">${ic("msg")}问这个项目</button><button data-addtask="${id}" class="outline">加待办</button>${p.url.startsWith("https://") ? `<a href="${e(p.url)}" target="_blank" rel="noopener">GitHub ↗</a>` : ""}</div>
 <h3 class="spaced">最近提交</h3>
 ${p.commits.map((c) => `<div class="commit"><small>${c.date}　${e(c.hash)}</small><p>${e(c.subject)}</p></div>`).join("") || "<p>本机目录暂不可用。</p>"}`,
  );
}
function settings() {
  const storage = S.demo
    ? "当前是虚构示例。关闭服务后会删除本次临时数据库，真实工作请用普通模式。"
    : "对话、待办和笔记保存在本机 SQLite 数据库中。删除对话不会删除已保存的事项。";
  const info = S.ai
    ? "可以用本地模型规划工具与整理资料。处理明确操作时直接使用工具。"
    : "已启用本地工具模式，支持查询、整理笔记、提取待办和生成复盘。模型接入方法见 README。";
  dialog(
    "工作区设置",
    `<h3>阿团 · ${S.demo ? "演示工作区" : "我的空间"}</h3><p>${info}</p>
 <div class="line"></div><h3>记录与隐私</h3><p>${storage}待办日期用于排序和筛选，暂不发送系统通知。</p>
 <p>连接的项目数为 ${S.projects.filter((x) => x.available).length}。${S.demo ? "所有提交、任务和笔记均为演示数据。" : "项目设置保存在 data/projects.json，重启后生效。"}</p>
 ${S.managed ? '<div class="line"></div><p>由阿团启动的模型空闲 8 分钟后会自动卸载。</p><button class="outline" data-action="unload">释放本机模型</button>' : ""}`,
  );
}
function download(name, text) {
  const url = URL.createObjectURL(
    new Blob([text], { type: "text/markdown;charset=utf-8" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download =
    (name || "阿团笔记").replace(/[\\/:*?"<>|]/g, "-").slice(0, 80) + ".md";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
function asNote(t) {
  const a = t.response;
  const title = a.title || t.question.slice(0, 48);
  const body =
    a.answer +
    (a.sources.length
      ? "\n\n## 参考记录\n" +
        a.sources
          .map(
            (s, i) =>
              `[${i + 1}] ${s.label}${s.url ? " · " + s.url : ""}\n${s.text}`,
          )
          .join("\n\n")
      : "");
  return {
    title,
    body: body.slice(0, 30000),
    project: a.scope.length === 1 ? a.scope[0] : "",
  };
}
function getTurn(id) {
  return turns.find((t) => t.id === Number(id));
}
async function click(b) {
  const d = b.dataset;
  if (b.id === "menu") {
    document.body.classList.toggle("open");
    return;
  }
  if (d.action === "close") {
    modal.close();
    return;
  }
  if (busy) return toast("正在处理问题，请稍等。");
  if (d.go) return go(d.go);
  if (b.id === "new") return go("chat");
  if (b.id === "refresh" || d.action === "refresh") {
    b.disabled = true;
    try {
      const value = page.querySelector("textarea")?.value;
      await reload(true);
      render();
      if (value) page.querySelector("textarea").value = value;
      toast("已刷新项目记录");
    } finally {
      b.disabled = false;
    }
    return;
  }
  if (b.id === "me" || b.id === "status") return settings();
  if (d.action === "unload") {
    await api("unload", {});
    modal.close();
    S.model = "off";
    status("off");
    return toast("本机模型已释放");
  }
  if (d.thread) return openThread(d.thread);
  if (d.cite) {
    const panel = b.closest(".msg").querySelector("details");
    const ref = panel?.querySelectorAll("article")[Number(d.cite) - 1];
    if (!ref) return toast("这条记录没有对应的来源。");
    panel.open = true;
    ref.scrollIntoView({ behavior: "smooth", block: "center" });
    ref.animate([{ background: "#dfdaff" }, { background: "transparent" }], {
      duration: 1800,
    });
    return;
  }
  if (d.forget)
    return confirmAction(
      "删除这段对话？",
      "仅删除对话记录，已经写入的待办和笔记会保留。",
      async () => {
        await api("forget", { id: d.forget });
        await reload();
        if (tid === Number(d.forget)) go("home");
        else render();
      },
    );
  if (d.project) return showProject(d.project);
  if (d.focus) {
    modal.close();
    go("chat");
    pid = d.focus;
    render();
    page.querySelector("textarea").focus();
    return;
  }
  if (d.addtask) return editor("task", { project: d.addtask });
  if (d.create) return editor(d.create);
  if (d.ask) {
    if (d.usefilter) pid = filter;
    return ask(d.ask);
  }
  if (d.deep) {
    const t = getTurn(d.deep);
    pid = t.response.scope.length === 1 ? t.response.scope[0] : "";
    return ask(t.question, "deep");
  }
  if (d.edit) {
    const x = find(d.edit);
    return editor(x.kind, x);
  }
  if (d.toggle) {
    const x = find(d.toggle);
    return save({ op: "toggle", id: x.id, updated: x.updated });
  }
  if (d.remove) {
    const x = find(d.remove);
    return confirmAction("删除这条" + pages[x.kind] + "？", x.title, () =>
      save({ op: "delete", id: x.id, updated: x.updated }),
    );
  }
  if (d.yes || d.no) {
    b.disabled = true;
    try {
      const checks = [
        ...b.closest(".proposal").querySelectorAll("input[type=checkbox]"),
      ];
      const selected = checks.length
        ? checks.filter((c) => c.checked).map((c) => Number(c.value))
        : undefined;
      const result = await api("decision", {
        id: Number(d.yes || d.no),
        accept: !!d.yes,
        selected,
      });
      turns = result.turns;
      await reload();
      render();
      toast(d.yes ? "已确认保存" : "已取消");
    } finally {
      b.disabled = false;
    }
    return;
  }
  if (d.copy) {
    await navigator.clipboard.writeText(getTurn(d.copy).response.answer);
    return toast("已复制回答");
  }
  if (d.keep) {
    const t = getTurn(d.keep);
    return editor(t.response.kind === "review" ? "review" : "note", asNote(t));
  }
  if (d.md) {
    const note = asNote(getTurn(d.md));
    return download(note.title, note.body);
  }
  if (d.action === "export") {
    const values = Object.fromEntries(new FormData($("#editor")));
    return download(values.title, "# " + values.title + "\n\n" + values.body);
  }
}
document.addEventListener("click", (ev) => {
  const b = ev.target.closest("button");
  if ((b && !b.closest("form")) || b?.type === "button")
    click(b).catch((ex) => toast(ex.message));
});
$("#mask").onclick = () => document.body.classList.remove("open");
document.addEventListener("keydown", (ev) => {
  if (ev.key === "Escape") document.body.classList.remove("open");
  if (
    (ev.ctrlKey || ev.metaKey) &&
    ev.key.toLowerCase() === "k" &&
    !modal.open
  ) {
    ev.preventDefault();
    go("chat");
  }
});
$("#new span").textContent = "Ctrl K";
renderIcons();
reload()
  .then(() => {
    render();
    setInterval(async () => {
      if (busy || document.hidden) return;
      try {
        const r = await api("status");
        S.model = r.model;
        status(S.model);
      } catch {
        $("#status span").textContent = "连接中断";
      }
    }, 15000);
  })
  .catch((ex) => {
    page.innerHTML = empty("refresh", "暂时无法连接工作台", ex.message);
  });

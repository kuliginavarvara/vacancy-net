// Адрес API. Пусто = тот же сервер, что отдал страницу.
// Если открываете страницу отдельно (python -m http.server 3000), впишите "http://127.0.0.1:8000".
const API = "https://diffuser-cloning-primate.ngrok-free.dev";
const VISIBLE = 10;          // сколько навыков группы видно сразу, остальные за кнопкой «+N»
const OTHER_VISIBLE = 24;    // то же для группы «Другое»
const MAX_CHIPS = 14;        // сколько навыков вакансии показывать на карточке
const PAGE = 20;             // сколько вакансий подгружать за раз

const state = { skills: new Set(), conds: new Set(), expanded: new Set(), catalog: null, offset: 0, query: "", picked: false };

const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
// null -> не указан; 0 -> не требуется; 1 -> «от 1 года»; иначе «от N лет»
const expText = y => y == null ? "не указан" : (y === 0 ? "не требуется" : "от " + y + (y === 1 || y === 1.5 ? " года" : " лет"));
const plural = (n, f) => { const m = n % 100, k = n % 10; return f[(m > 10 && m < 20) ? 2 : k === 1 ? 0 : (k > 1 && k < 5) ? 1 : 2]; };

// Подсветка: start/end посчитаны по символам Unicode, поэтому индексируем по кодовым точкам, как Python
function highlight(text, ents) {
  const chars = Array.from(text);
  const sorted = [...ents].sort((a, b) => a.start - b.start);
  let out = "", pos = 0;
  for (const e of sorted) {
    if (e.start < pos) continue;
    out += esc(chars.slice(pos, e.start).join(""));
    out += `<mark class="${e.type}" title="${e.type}">${esc(chars.slice(e.start, e.end).join(""))}</mark>`;
    pos = e.end;
  }
  return out + esc(chars.slice(pos).join(""));
}

async function api(url, opts = {}) {
  const headers = { "ngrok-skip-browser-warning": "true", ...(opts.headers || {}) };
  const r = await fetch(API + url, { ...opts, headers });
  const data = await r.json();
  if (!r.ok) throw new Error(data.message || "Ошибка сервера");
  return data;
}

// ---------- навыки по группам ----------
const chipHtml = (s, extra = "") =>
  `<span class="ch${extra}${state.skills.has(s.key) ? " on" : ""}" data-key="${esc(s.key)}">${esc(s.label)}<small>${s.count}</small></span>`;

function renderSkills() {
  const box = $("skillGroups");
  if (!state.catalog) return;
  const q = $("skillSearch").value.trim().toLowerCase();
  const hit = s => !q || s.label.toLowerCase().includes(q) || s.key.includes(q);
  const groups = state.catalog.groups.map(g => ({ id: g.id, title: g.title, parent: g.parent, items: g.items }));
  groups.push({ id: "other", title: "Другое", parent: null,
                items: state.catalog.other.filter(s => q || s.count >= 2) });
  const rows = [];
  for (const g of groups) {
    const items = g.items.filter(hit);
    const parentHit = g.parent && hit(g.parent);
    if (!items.length && !parentHit) continue;
    const limit = g.id === "other" ? OTHER_VISIBLE : VISIBLE;
    const open = q || state.expanded.has(g.id);
    const shown = open ? items : items.slice(0, limit);
    const rest = items.length - shown.length;
    const left = g.parent
      ? `<span class="group-title">${esc(g.title)}</span>${chipHtml(g.parent, " parent-chip")}`
      : `<span class="group-title">${esc(g.title)}</span>`;
    const more = rest > 0 ? `<span class="ch more" data-more="${g.id}">+${rest}</span>` : "";
    rows.push(`<div class="skill-row"><div class="skill-parent">${left}</div>` +
              `<div class="skill-subs">${shown.map(s => chipHtml(s)).join("")}${more}</div></div>`);
  }
  box.innerHTML = rows.join("") || '<span class="sub">Ничего не найдено</span>';
}

function renderConds() {
  $("conds").innerHTML = state.catalog.conditions.map(c =>
    `<span class="ch cond${state.conds.has(c.tag) ? " on" : ""}" data-tag="${esc(c.tag)}">${esc(c.label)}<small>${c.count}</small></span>`).join("");
}

async function loadCatalog() {
  try {
    state.catalog = await api("/api/skills");
    $("sub").textContent = `Отметьте языки, библиотеки, направления и важные условия (частоты по ${state.catalog.vacancies} вакансиям)`;
    renderSkills();
    renderConds();
  } catch (e) {
    $("skillGroups").innerHTML = `<span class="error">${esc(e.message)}</span>`;
  }
}

// ---------- поиск ----------
function card(v, picked) {
  const shown = v.skills.slice(0, MAX_CHIPS);
  const rest = v.skills.length - shown.length;
  const chips = shown.map(s => `<span class="mt${s.matched ? " y" : ""}">${esc(s.label)}</span>`).join("") +
                (rest > 0 ? `<span class="mt">+${rest}</span>` : "");
  const badge = picked ? `<span class="mt y">совпало ${v.matched} из ${v.total_skills} навыков</span>` : "";
  const who = [v.company, v.source].filter(Boolean).map(esc).join(" · ");
  const link = (v.url || "").trim() ? ` · <a href="${esc(v.url.trim())}" target="_blank" rel="noopener">открыть</a>` : "";
  const conds = v.conditions.length ? v.conditions.map(c => `<span class="mt cond">${esc(c.label)}</span>`).join("") : "не указаны";
  return `<div class="panel"><div class="vac-head"><span class="vac-title">${esc(v.name || "Без названия")}</span>${badge}</div>` +
    `<div class="vac-meta">${who}${link}</div><div>${chips}</div>` +
    `<p class="vac-meta">Опыт: <span class="mt exp">${expText(v.min_experience_years)}</span> Условия: ${conds}</p>` +
    `<details><summary>Показать текст вакансии</summary><div class="vac-snip">${highlight(v.text, v.entities)}</div></details></div>`;
}

async function search(reset = true) {
  if (reset) {                                    // новый поиск: запоминаем фильтры, чтобы «Показать ещё» брало те же
    const q = new URLSearchParams();
    state.skills.forEach(k => q.append("skill", k));
    state.conds.forEach(t => q.append("condition", t));
    const exp = $("exp").value;
    if (exp !== "") q.append("max_exp", exp);
    state.query = q.toString();
    state.picked = state.skills.size > 0;
    state.offset = 0;
    $("results").innerHTML = "";
  }
  $("searchError").textContent = "";
  try {
    const data = await api(`/api/vacancies?${state.query}&limit=${PAGE}&offset=${state.offset}`);
    state.offset += data.items.length;
    $("results").insertAdjacentHTML("beforeend", data.items.map(v => card(v, state.picked)).join(""));
    $("found").textContent = `Найдено ${data.total} ${plural(data.total, ["вакансия", "вакансии", "вакансий"])}` +
      (state.picked ? ", сначала самые подходящие" : "") +
      (state.offset < data.total ? ` (показаны ${state.offset})` : "");
    $("more").hidden = state.offset >= data.total;
  } catch (e) {
    $("searchError").textContent = e.message;
  }
}

// ---------- проверка на своём тексте ----------
async function extract() {
  const text = $("text").value;
  const out = $("extracted");
  out.innerHTML = '<p class="sub">обработка…</p>';
  try {
    const d = await api("/extract", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) });
    const by = t => d.entities.filter(e => e.type === t).map(e => `<span class="mt">${esc(e.text)}</span>`).join("") || '<span class="sub">не найдено</span>';
    out.innerHTML = `<div class="vac-snip">${highlight(text, d.entities)}</div>` +
      `<p class="vac-meta">Навыки: ${by("skill")}</p><p class="vac-meta">Условия: ${by("conditionals")}</p>` +
      `<p class="vac-meta">Опыт: ${by("experience")} · требуемый опыт: ${expText(d.min_experience_years)}</p>`;
  } catch (e) {
    out.innerHTML = `<p class="error">${esc(e.message)}</p>`;
  }
}

// ---------- события ----------
$("skillGroups").addEventListener("click", ev => {
  const el = ev.target.closest(".ch");
  if (!el) return;
  if (el.dataset.more) { state.expanded.add(el.dataset.more); renderSkills(); return; }
  const k = el.dataset.key;
  state.skills.has(k) ? state.skills.delete(k) : state.skills.add(k);
  renderSkills();
});
$("conds").addEventListener("click", ev => {
  const el = ev.target.closest(".ch");
  if (!el) return;
  const t = el.dataset.tag;
  state.conds.has(t) ? state.conds.delete(t) : state.conds.add(t);
  renderConds();
});
$("skillSearch").addEventListener("input", renderSkills);
$("go").addEventListener("click", () => search(true));
$("more").addEventListener("click", () => search(false));
$("extract").addEventListener("click", extract);
loadCatalog().then(() => search(true));

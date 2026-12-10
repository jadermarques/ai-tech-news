// Radar de IA e Tecnologia — interface (JavaScript puro, sem build)
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const PAGE = 50;
const TYPE_LABEL = { rss: "RSS", youtube: "YouTube", site: "Site" };
const state = { meta: null, sources: [], page: 0, total: 0, items: [], selected: new Set(), digest: "", filters: { categories: [], groups: [], types: [], source_ids: [] } };

async function api(path, opts = {}) {
  const o = { headers: { "Content-Type": "application/json" }, ...opts };
  if (o.body && typeof o.body !== "string") o.body = JSON.stringify(o.body);
  const r = await fetch(path, o);
  if (!r.ok) {
    let msg = r.statusText;
    try { const j = await r.json(); msg = j.detail || msg; } catch (_) {}
    throw new Error(msg);
  }
  return r.headers.get("content-type")?.includes("json") ? r.json() : r;
}
function toast(msg, ms = 2800) { const t = $("#toast"); t.textContent = msg; t.classList.add("show"); clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove("show"), ms); }
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
function fmtDate(iso) {
  if (!iso) return "";
  const d = new Date(iso); if (isNaN(d)) return iso;
  return d.toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", year: "2-digit", hour: "2-digit", minute: "2-digit" });
}
function md(text) {
  const lines = esc(text).split("\n"); let html = "", inList = false;
  const inline = (s) => s.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/(^|\W)_(.+?)_(\W|$)/g, "$1<i>$2</i>$3")
    .replace(/\[([^\]]+)\]\((https?:[^)]+)\)/g, '<a href="$2" target="_blank">$1</a>');
  for (const l of lines) {
    const li = l.match(/^\s*(?:[-*]|\d+\.)\s+(.*)/);
    if (li) { if (!inList) { html += "<ul>"; inList = true; } html += `<li>${inline(li[1])}</li>`; continue; }
    if (inList) { html += "</ul>"; inList = false; }
    const h = l.match(/^(#{1,4})\s+(.*)/);
    if (h) html += `<h2>${inline(h[2])}</h2>`; else if (l.trim()) html += `<p>${inline(l)}</p>`;
  }
  return html + (inList ? "</ul>" : "");
}

// ---------------------------------------------------------------- abas
$$(".tabs button").forEach((b) => b.addEventListener("click", () => {
  $$(".tabs button").forEach((x) => x.classList.toggle("active", x === b));
  $$(".tab").forEach((t) => t.classList.toggle("active", t.id === `tab-${b.dataset.tab}`));
  ({ review: refreshReview, sources: loadSources, runs: loadRuns, settings: loadSettings })[b.dataset.tab]();
}));

// ---------------------------------------------------------------- filtros
function currentFilters(extra = {}) {
  const f = state.filters;
  return {
    period: $("#f-period").value, date_from: $("#f-from").value || null, date_to: $("#f-to").value || null,
    q: $("#f-q").value.trim() || null, unread: $("#f-unread").checked, starred: $("#f-starred").checked,
    categories: f.categories, groups: f.groups, types: f.types, source_ids: f.source_ids, ...extra,
  };
}
function renderChecklist(el, entries, key) {
  el.innerHTML = entries.map((e) => `<label><input type="checkbox" value="${esc(e.value)}" ${state.filters[key].includes(e.value) ? "checked" : ""}> <span>${esc(e.label)}</span><span class="n">${e.n ?? ""}</span></label>`).join("") || '<span class="muted">—</span>';
  $$("input", el).forEach((cb) => cb.addEventListener("change", () => {
    const v = key === "source_ids" ? Number(cb.value) : cb.value;
    const arr = state.filters[key];
    if (cb.checked) arr.push(v); else arr.splice(arr.indexOf(v), 1);
    state.page = 0; refreshReview();
  }));
}
async function renderSidebar() {
  // contagens sem o próprio filtro, para mostrar o que existe em cada opção
  const base = currentFilters({ categories: [], groups: [], types: [], source_ids: [] });
  const st = await api("/api/items/stats", { method: "POST", body: base });
  const count = (arr, k) => Object.fromEntries(arr.map((x) => [x[k] ?? x.key, x.n]));
  const cc = count(st.by_category, "key"), gc = count(st.by_group, "key"), tc = count(st.by_type, "key"), sc = count(st.by_source, "id");
  renderChecklist($("#f-categories"), state.meta.categories.map((c) => ({ value: c, label: c, n: cc[c] || 0 })).sort((a, b) => b.n - a.n), "categories");
  renderChecklist($("#f-groups"), state.meta.groups.map((g) => ({ value: g, label: g, n: gc[g] || 0 })), "groups");
  renderChecklist($("#f-types"), state.meta.types.map((t) => ({ value: t, label: TYPE_LABEL[t], n: tc[t] || 0 })), "types");
  renderChecklist($("#f-sources"), state.sources.filter((s) => sc[s.id]).map((s) => ({ value: s.id, label: s.name, n: sc[s.id] })).sort((a, b) => b.n - a.n), "source_ids");
}
["#f-period", "#f-from", "#f-to", "#f-unread", "#f-starred", "#sort"].forEach((s) => $(s).addEventListener("change", () => {
  $("#f-custom").classList.toggle("hidden", $("#f-period").value !== "custom"); state.page = 0; refreshReview();
}));
let qTimer; $("#f-q").addEventListener("input", () => { clearTimeout(qTimer); qTimer = setTimeout(() => { state.page = 0; refreshReview(); }, 350); });
$("#btn-clear").addEventListener("click", () => {
  state.filters = { categories: [], groups: [], types: [], source_ids: [] };
  $("#f-q").value = ""; $("#f-unread").checked = $("#f-starred").checked = false; $("#f-period").value = "7d";
  $("#f-custom").classList.add("hidden"); state.page = 0; refreshReview();
});

// ---------------------------------------------------------------- painel de revisão
function bars(el, data, { clickable = false, max = 12 } = {}) {
  const top = data.slice(0, max); const m = Math.max(1, ...top.map((d) => d.n));
  el.innerHTML = top.map((d) => `<div class="bar ${clickable && state.filters.categories.includes(d.key) ? "active" : ""}" data-key="${esc(d.key)}">
    <span class="label" title="${esc(d.key)}">${esc(d.key ?? "(sem)")}</span><span class="track"><span class="fill" style="width:${(100 * d.n) / m}%;display:block"></span></span><span class="n">${d.n}</span></div>`).join("")
    || '<span class="muted">Nenhum item ainda. Clique em “Coletar agora”.</span>';
  if (clickable) $$(".bar", el).forEach((b) => b.addEventListener("click", () => {
    const k = b.dataset.key, arr = state.filters.categories;
    if (arr.includes(k)) arr.splice(arr.indexOf(k), 1); else arr.push(k);
    state.page = 0; refreshReview();
  }));
}
async function refreshReview() {
  if (!state.meta) return;
  const f = currentFilters();
  const [st, res] = await Promise.all([
    api("/api/items/stats", { method: "POST", body: f }),
    api(`/api/items/search?limit=${PAGE}&offset=${state.page * PAGE}&sort=${$("#sort").value}`, { method: "POST", body: f }),
    renderSidebar(),
  ]);
  $("#s-total").textContent = st.total; $("#s-unread").textContent = st.unread; $("#s-sources").textContent = st.by_source.length;
  bars($("#cat-bars"), st.by_category, { clickable: true, max: 20 });
  bars($("#src-bars"), st.by_source, { max: 10 });
  bars($("#day-bars"), st.by_day.map((d) => ({ ...d, key: d.key?.split("-").reverse().join("/") })), { max: 10 });
  state.items = res.items; state.total = res.total;
  renderItems();
}
function renderItems() {
  const el = $("#items");
  if (!state.items.length) { el.innerHTML = '<div class="empty">Nada por aqui com esses filtros.</div>'; }
  else el.innerHTML = state.items.map((it) => `
    <div class="item ${it.is_read ? "read" : ""}" data-id="${it.id}">
      <input type="checkbox" class="sel" ${state.selected.has(it.id) ? "checked" : ""}>
      <div>
        <a class="title" href="${esc(it.url)}" target="_blank" rel="noopener">${esc(it.title)}</a>
        <div class="meta"><span>${esc(it.source_name || "(fonte removida)")}</span><span>${fmtDate(it.published || it.fetched_at)}</span>
          <span class="tag">${esc(it.category)}</span>${it.source_type ? `<span class="tag type">${TYPE_LABEL[it.source_type]}</span>` : ""}
          ${it.summary_ai ? '<span class="tag ai">resumo IA</span>' : ""}</div>
        <div class="summary">${esc(it.summary || "")}</div>
      </div>
      <div class="actions">
        <button class="star ${it.starred ? "on" : ""}" title="Favorito">★</button>
        <button class="readbtn" title="${it.is_read ? "Marcar como não lido" : "Marcar como lido"}">${it.is_read ? "○" : "✓"}</button>
      </div>
    </div>`).join("");
  const pages = Math.max(1, Math.ceil(state.total / PAGE));
  $("#page-info").textContent = `Página ${state.page + 1} de ${pages} · ${state.total} itens`;
  $("#prev").disabled = state.page === 0; $("#next").disabled = state.page + 1 >= pages;
  $("#sel-page").checked = state.items.length > 0 && state.items.every((i) => state.selected.has(i.id));
  updateSelCount();
}
function updateSelCount() { $("#s-selected").textContent = state.selected.size; $("#ex-scope").value = state.selected.size ? "selected" : "filtered"; }
$("#items").addEventListener("click", async (e) => {
  const row = e.target.closest(".item"); if (!row) return; const id = Number(row.dataset.id);
  const it = state.items.find((i) => i.id === id);
  if (e.target.classList.contains("sel")) { e.target.checked ? state.selected.add(id) : state.selected.delete(id); updateSelCount(); return; }
  if (e.target.classList.contains("star")) { it.starred = !it.starred; await api(`/api/items/${id}`, { method: "PATCH", body: { starred: it.starred } }); renderItems(); }
  if (e.target.classList.contains("readbtn")) { it.is_read = !it.is_read; await api(`/api/items/${id}`, { method: "PATCH", body: { is_read: it.is_read } }); renderItems(); }
  if (e.target.classList.contains("title") && !it.is_read) { it.is_read = true; api(`/api/items/${id}`, { method: "PATCH", body: { is_read: true } }).then(renderItems); }
});
$("#prev").addEventListener("click", () => { state.page--; refreshReview(); });
$("#next").addEventListener("click", () => { state.page++; refreshReview(); });
$("#sel-page").addEventListener("change", (e) => { state.items.forEach((i) => e.target.checked ? state.selected.add(i.id) : state.selected.delete(i.id)); renderItems(); });
$("#sel-none").addEventListener("click", () => { state.selected.clear(); renderItems(); });
$("#sel-all").addEventListener("click", async () => {
  const res = await api("/api/items/search?limit=1000", { method: "POST", body: currentFilters() });
  res.items.forEach((i) => state.selected.add(i.id)); renderItems(); toast(`${res.items.length} itens selecionados`);
});
$$("[data-bulk]").forEach((b) => b.addEventListener("click", async () => {
  if (!state.selected.size) return toast("Selecione itens primeiro");
  const action = b.dataset.bulk;
  if (action === "delete" && !confirm(`Excluir ${state.selected.size} itens?`)) return;
  await api("/api/items/bulk", { method: "POST", body: { ids: [...state.selected], action } });
  if (action === "delete") state.selected.clear();
  toast("Pronto"); refreshReview();
}));
$("#btn-ai-sum").addEventListener("click", async () => {
  if (!state.selected.size) return toast("Selecione os itens que quer resumir com IA");
  const b = $("#btn-ai-sum"); b.disabled = true; b.textContent = "Resumindo…";
  try { const r = await api("/api/items/summarize", { method: "POST", body: { ids: [...state.selected] } }); toast(`${r.summarized} resumos gerados`); refreshReview(); }
  catch (e) { toast(e.message, 5000); } finally { b.disabled = false; b.textContent = "✨ Resumir com IA"; }
});

function scopeFilters() {
  const useSel = $("#ex-scope").value === "selected" && state.selected.size;
  return useSel ? { period: "all", ids: [...state.selected], categories: [], groups: [], types: [], source_ids: [] } : currentFilters();
}
async function makeDigest(useAi) {
  const el = $("#digest"); el.classList.remove("muted"); el.textContent = useAi ? "Gerando resumo com IA… (pode levar alguns segundos)" : "Gerando…";
  try {
    const r = await api("/api/digest", { method: "POST", body: { filters: scopeFilters(), use_ai: useAi } });
    state.digest = r.markdown; el.innerHTML = md(r.markdown);
  } catch (e) { el.textContent = e.message; }
}
$("#btn-digest").addEventListener("click", () => makeDigest(false));
$("#btn-digest-ai").addEventListener("click", () => makeDigest(true));

$("#btn-export").addEventListener("click", async () => {
  if ($("#ex-scope").value === "selected" && !state.selected.size) return toast("Nenhum item selecionado. Escolha “Todos os itens filtrados” ou selecione itens.");
  const body = { format: $("#ex-format").value, filters: scopeFilters(), title: $("#ex-title").value, mark_read: $("#ex-read").checked,
    digest: $("#ex-digest").checked && state.digest ? state.digest : null };
  try {
    const r = await api("/api/export", { method: "POST", body });
    const blob = await r.blob();
    const name = (r.headers.get("content-disposition") || "").match(/filename="(.+)"/)?.[1] || `noticias.${body.format}`;
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; a.click(); URL.revokeObjectURL(a.href);
    toast("Arquivo exportado"); if (body.mark_read) refreshReview();
  } catch (e) { toast(e.message, 5000); }
});

// ---------------------------------------------------------------- coleta
let pollTimer;
async function pollStatus() {
  const s = await api("/api/collect/status");
  const btn = $("#btn-collect"), el = $("#collect-status");
  if (s.running) {
    btn.disabled = true; btn.textContent = "Coletando…";
    el.textContent = `${s.current} ${s.progress}/${s.total}`;
    clearTimeout(pollTimer); pollTimer = setTimeout(pollStatus, 1500);
    state._wasRunning = true;
  } else {
    btn.disabled = false; btn.textContent = "⟳ Coletar agora";
    const lr = s.last_run;
    el.textContent = (lr ? `Última coleta: ${fmtDate(lr.started_at)} (${lr.new_items ?? 0} novos)` : "Nenhuma coleta ainda") + (s.next_run ? ` · Próxima: ${fmtDate(s.next_run)}` : "");
    if (state._wasRunning) { state._wasRunning = false; toast(`Coleta concluída: ${lr?.new_items ?? 0} itens novos, ${lr?.errors ?? 0} fontes com erro`, 4500); await loadMeta(); refreshReview(); }
    clearTimeout(pollTimer); pollTimer = setTimeout(pollStatus, 60000);
  }
}
$("#btn-collect").addEventListener("click", async () => {
  try { await api("/api/collect", { method: "POST", body: {} }); state._wasRunning = true; pollStatus(); }
  catch (e) { toast(e.message); }
});

// ---------------------------------------------------------------- fontes
async function loadMeta() {
  [state.meta, state.sources] = await Promise.all([api("/api/meta"), api("/api/sources")]);
  $("#groups-list").innerHTML = state.meta.groups.map((g) => `<option value="${esc(g)}">`).join("");
}
async function loadSources() {
  await loadMeta();
  const q = $("#src-filter").value.toLowerCase();
  const list = state.sources.filter((s) => !q || `${s.name} ${s.url} ${s.group_name}`.toLowerCase().includes(q));
  $("#src-count").textContent = `(${state.sources.filter((s) => s.enabled).length} ativas de ${state.sources.length})`;
  let html = "", group = null;
  for (const s of list) {
    if (s.group_name !== group) { group = s.group_name; html += `<tr class="group"><td colspan="8">${esc(group)}</td></tr>`; }
    const ok = (s.last_status || "").startsWith("ok");
    html += `<tr data-id="${s.id}">
      <td><input type="checkbox" class="toggle" ${s.enabled ? "checked" : ""}></td>
      <td><b>${esc(s.name)}</b><div class="url" title="${esc(s.url)}"><a href="${esc(s.url)}" target="_blank" class="muted">${esc(s.url.length > 70 ? s.url.slice(0, 70) + "…" : s.url)}</a></div></td>
      <td>${TYPE_LABEL[s.type]}</td><td>${esc(s.group_name)}</td><td>${esc(s.category || "automática")}</td><td>${s.item_count}</td>
      <td>${s.last_fetched ? fmtDate(s.last_fetched) : "—"}<div class="${ok ? "status-ok" : "status-err"}" style="font-size:12px">${esc(s.last_status || "")}</div></td>
      <td style="white-space:nowrap"><button class="edit">Editar</button> <button class="fetch" title="Coletar só esta fonte">⟳</button> <button class="del danger">✕</button></td></tr>`;
  }
  $("#src-table tbody").innerHTML = html || '<tr><td colspan="8" class="empty">Nenhuma fonte.</td></tr>';
}
$("#src-filter").addEventListener("input", loadSources);
$("#src-table").addEventListener("click", async (e) => {
  const tr = e.target.closest("tr[data-id]"); if (!tr) return; const id = Number(tr.dataset.id);
  const s = state.sources.find((x) => x.id === id);
  if (e.target.classList.contains("toggle")) { await api(`/api/sources/${id}`, { method: "PATCH", body: { enabled: e.target.checked } }); toast(e.target.checked ? "Fonte ativada" : "Fonte desativada"); }
  if (e.target.classList.contains("edit")) openSourceDialog(s);
  if (e.target.classList.contains("fetch")) { await api("/api/collect", { method: "POST", body: { source_ids: [id] } }).catch((err) => toast(err.message)); toast("Coletando esta fonte…"); state._wasRunning = true; pollStatus(); setTimeout(loadSources, 4000); }
  if (e.target.classList.contains("del")) {
    if (!confirm(`Remover a fonte “${s.name}”?`)) return;
    const delItems = confirm("Apagar também as notícias já coletadas dessa fonte? (OK = apagar, Cancelar = manter)");
    await api(`/api/sources/${id}?delete_items=${delItems}`, { method: "DELETE" }); toast("Fonte removida"); loadSources();
  }
});
const HINTS = {
  rss: "Cole o endereço do feed RSS ou Atom (geralmente termina em /feed, /rss ou .xml).",
  youtube: "Cole o link do canal (https://www.youtube.com/@canal ou /channel/UC…) ou só o ID do canal (UC…).",
  site: "Cole a página que lista as notícias (ex.: https://site.com/blog). O app procura um feed RSS nela e, se não houver, extrai os links dos artigos.",
};
function openSourceDialog(s = null) {
  const f = $("#src-form"); f.reset(); $("#test-result").textContent = ""; $("#test-result").className = "test-result";
  $("#src-dialog-title").textContent = s ? "Editar fonte" : "Nova fonte";
  f.category.innerHTML = '<option value="">Automática (por palavras-chave)</option>' + state.meta.categories.map((c) => `<option>${esc(c)}</option>`).join("");
  const v = s || { type: "rss", group_name: "Outros", language: "en", max_items: 20, enabled: 1, category: "" };
  for (const k of ["id", "name", "url", "type", "group_name", "language", "max_items", "notes"]) f[k].value = v[k] ?? "";
  f.category.value = v.category || ""; f.enabled.checked = !!v.enabled;
  $("#type-hint").textContent = HINTS[f.type.value];
  $("#src-dialog").showModal();
}
$("#src-form").type.addEventListener("change", (e) => { $("#type-hint").textContent = HINTS[e.target.value]; });
function sourcePayload() {
  const f = $("#src-form");
  return { name: f.name.value.trim(), url: f.url.value.trim(), type: f.type.value, group_name: f.group_name.value.trim() || "Outros", category: f.category.value || null,
    language: f.language.value, max_items: Number(f.max_items.value || 20), enabled: f.enabled.checked, notes: f.notes.value };
}
$("#btn-new-source").addEventListener("click", () => openSourceDialog());
$("#btn-cancel").addEventListener("click", () => $("#src-dialog").close());
$("#btn-test").addEventListener("click", async () => {
  const el = $("#test-result"); el.className = "test-result"; el.textContent = "Testando…";
  const r = await api("/api/sources/test", { method: "POST", body: sourcePayload() }).catch((e) => ({ ok: false, error: e.message }));
  if (r.ok) { el.className = "test-result ok"; el.innerHTML = `✓ Funcionou: ${r.count} itens encontrados.<br>` + r.sample.map((i) => `• ${esc(i.title)}`).join("<br>"); if (r.url) $("#src-form").url.value = r.url; }
  else { el.className = "test-result err"; el.textContent = `✕ ${r.error}`; }
});
$("#src-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const id = $("#src-form").id.value;
  try {
    await api(id ? `/api/sources/${id}` : "/api/sources", { method: id ? "PUT" : "POST", body: sourcePayload() });
    $("#src-dialog").close(); toast("Fonte salva"); loadSources();
  } catch (err) { $("#test-result").className = "test-result err"; $("#test-result").textContent = err.message; }
});
$("#btn-src-export").addEventListener("click", () => { location.href = "/api/sources/export"; });
$("#src-import").addEventListener("change", async (e) => {
  const file = e.target.files[0]; if (!file) return;
  try { const data = JSON.parse(await file.text()); const r = await api("/api/sources/import", { method: "POST", body: data }); toast(`${r.added} fontes importadas`); loadSources(); }
  catch (err) { toast(`Arquivo inválido: ${err.message}`); }
  e.target.value = "";
});
$("#btn-src-restore").addEventListener("click", async () => { const r = await api("/api/sources/restore-defaults", { method: "POST" }); toast(`${r.added} fontes padrão restauradas`); loadSources(); });

// ---------------------------------------------------------------- execuções
async function loadRuns() {
  const runs = await api("/api/runs");
  $("#runs-table tbody").innerHTML = runs.map((r) => `<tr><td>${fmtDate(r.started_at)}</td><td>${esc(r.trigger)}</td><td>${r.new_items ?? "…"}</td><td>${r.errors ?? ""}</td>
    <td><details><summary>ver</summary><pre>${esc(r.log || "em andamento")}</pre></details></td></tr>`).join("") || '<tr><td colspan="5" class="empty">Nenhuma coleta ainda.</td></tr>';
}

// ---------------------------------------------------------------- configurações
async function loadSettings() {
  const s = await api("/api/settings"); const f = $("#settings-form");
  for (const [k, v] of Object.entries(s)) { const el = f[k]; if (!el) continue; if (el.type === "checkbox") el.checked = v === "true"; else el.value = v; }
  const st = await api("/api/collect/status");
  $("#next-run").textContent = st.next_run ? `Próxima coleta automática: ${fmtDate(st.next_run)}` : "Coleta automática desligada.";
}
$("#settings-form").addEventListener("submit", async (e) => {
  e.preventDefault(); const f = e.target; const body = {};
  for (const el of f.elements) if (el.name) body[el.name] = el.type === "checkbox" ? String(el.checked) : el.value;
  await api("/api/settings", { method: "PUT", body }); toast("Configurações salvas"); loadSettings(); pollStatus();
});

// ---------------------------------------------------------------- início
(async function init() {
  await loadMeta();
  await refreshReview();
  pollStatus();
})();

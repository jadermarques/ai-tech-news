"""Coleta de notícias: RSS/Atom, canais do YouTube e páginas de sites."""
from __future__ import annotations

import calendar
import json
import logging
import re
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin, urlparse

import feedparser

from . import db
from .categorize import categorize
from .summarize import ai_summary, clean_html, extractive_summary

log = logging.getLogger(__name__)

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36 ai-tech-news/1.0"
TIMEOUT = 25
_run_lock = threading.Lock()
_state = {"running": False, "progress": 0, "total": 0, "current": ""}


def run_state() -> dict:
    return dict(_state)


def http_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read()


# ---------------------------------------------------------------- YouTube

YT_FEED = "https://www.youtube.com/feeds/videos.xml?channel_id={}"


def resolve_youtube(url_or_id: str, fetch=http_get) -> str:
    """Converte URL de canal, @handle ou ID (UC...) na URL do feed RSS do canal."""
    v = url_or_id.strip()
    if "feeds/videos.xml" in v:
        return v
    m = re.fullmatch(r"UC[\w-]{22}", v)
    if m:
        return YT_FEED.format(v)
    m = re.search(r"/channel/(UC[\w-]{22})", v)
    if m:
        return YT_FEED.format(m.group(1))
    if v.startswith("@"):
        v = f"https://www.youtube.com/{v}"
    if not v.startswith("http"):
        v = f"https://www.youtube.com/@{v}"
    page = fetch(v).decode("utf-8", "ignore")
    m = re.search(r'"(?:channelId|externalId)":"(UC[\w-]{22})"', page) or re.search(r"channel_id=(UC[\w-]{22})", page)
    if not m:
        raise ValueError("Não encontrei o ID do canal nessa página do YouTube")
    return YT_FEED.format(m.group(1))


# ---------------------------------------------------------------- parsing

def _entry_date(e) -> str | None:
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        t = e.get(key)
        if t:
            try:
                return datetime.fromtimestamp(calendar.timegm(t), tz=timezone.utc).replace(microsecond=0).isoformat()
            except Exception:
                continue
    return None


def parse_feed(raw: bytes, max_items: int) -> list[dict]:
    feed = feedparser.parse(raw)
    if feed.bozo and not feed.entries:
        raise ValueError(f"Feed inválido: {feed.get('bozo_exception')}")
    items = []
    for e in feed.entries[:max_items]:
        link = e.get("link") or ""
        if not link and e.get("links"):
            link = e["links"][0].get("href", "")
        if not link:
            continue
        content = ""
        if e.get("content"):
            content = e["content"][0].get("value", "")
        content = content or e.get("summary", "") or e.get("description", "")
        if not content and e.get("media_description"):
            content = e.get("media_description")
        items.append(
            {
                "title": clean_html(e.get("title", "")) or link,
                "url": link,
                "author": e.get("author", ""),
                "published": _entry_date(e),
                "content": content,
            }
        )
    return items


def find_feed_link(html_text: str, base_url: str) -> str | None:
    for m in re.finditer(r"<link[^>]+>", html_text, re.I):
        tag = m.group(0)
        if re.search(r"type=[\"']application/(rss|atom)\+xml", tag, re.I):
            h = re.search(r"href=[\"']([^\"']+)", tag)
            if h:
                return urljoin(base_url, h.group(1))
    return None


def parse_site(html_text: str, base_url: str, max_items: int) -> list[dict]:
    """Extrai links de artigos de uma página de listagem (ex.: /news, /blog)."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html_text, "html.parser")
    base = urlparse(base_url)
    base_path = base.path.rstrip("/")
    seen, items = set(), []
    for a in soup.find_all("a", href=True):
        href = urljoin(base_url, a["href"]).split("#")[0]
        p = urlparse(href)
        if p.netloc != base.netloc:
            continue
        path = p.path.rstrip("/")
        if base_path and (not path.startswith(base_path + "/") or path == base_path):
            continue
        if not base_path and path.count("/") < 1:
            continue
        if re.search(r"/(tag|tags|category|categories|author|page|search|topics?)/", path + "/"):
            continue
        heading = a.find(["h1", "h2", "h3", "h4"])
        title = clean_html(heading.get_text(" ") if heading else a.get_text(" "))
        if len(title) < 15 or href in seen:
            continue
        seen.add(href)
        snippet = ""
        p_tag = a.find("p")
        if p_tag:
            snippet = clean_html(p_tag.get_text(" "))
        items.append({"title": title[:300], "url": href, "author": "", "published": None, "content": snippet})
        if len(items) >= max_items:
            break
    return items


def fetch_source(src: dict, fetch=http_get) -> list[dict]:
    max_items = int(src.get("max_items") or 20)
    stype = src.get("type", "rss")
    url = src["url"]
    if stype == "youtube":
        url = resolve_youtube(url, fetch)
        return parse_feed(fetch(url), max_items)
    raw = fetch(url)
    if stype == "site":
        text = raw.decode("utf-8", "ignore")
        if text.lstrip()[:200].lower().startswith(("<?xml", "<rss", "<feed")):
            return parse_feed(raw, max_items)
        feed_url = find_feed_link(text, url)
        if feed_url:
            try:
                items = parse_feed(fetch(feed_url), max_items)
                if items:
                    return items
            except Exception as exc:  # cai para extração HTML
                log.info("feed descoberto falhou em %s: %s", feed_url, exc)
        return parse_site(text, url, max_items)
    return parse_feed(raw, max_items)


# ---------------------------------------------------------------- execução

def _store_items(src: dict, items: list[dict]) -> list[int]:
    new_ids = []
    with db.get_conn() as conn:
        for it in items:
            exists = conn.execute("SELECT 1 FROM items WHERE url = ?", (it["url"],)).fetchone()
            if exists:
                continue
            text = clean_html(it.get("content") or "")
            category, tags = categorize(it["title"], text, src.get("category"))
            summary = extractive_summary(text) or ""
            cur = conn.execute(
                """INSERT OR IGNORE INTO items(source_id, title, url, author, published, fetched_at, content, summary,
                   category, tags) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    src["id"], it["title"], it["url"], it.get("author", ""), it.get("published"), db.now_iso(),
                    text[:20000], summary, category, json.dumps(tags, ensure_ascii=False),
                ),
            )
            if cur.rowcount:
                new_ids.append(cur.lastrowid)
    return new_ids


def collect_one(src: dict, fetch=http_get) -> tuple[int, str, list[int]]:
    try:
        items = fetch_source(src, fetch)
        new_ids = _store_items(src, items)
        status = f"ok: {len(items)} itens lidos, {len(new_ids)} novos"
        return len(new_ids), status, new_ids
    except Exception as exc:
        return 0, f"erro: {type(exc).__name__}: {str(exc)[:200]}", []
    finally:
        _state["progress"] += 1


def summarize_with_ai(item_ids: list[int], settings: dict | None = None) -> int:
    settings = settings or db.get_settings()
    key = settings.get("anthropic_api_key")
    if not key:
        return 0
    model = settings.get("anthropic_model") or db.DEFAULT_SETTINGS["anthropic_model"]
    done = 0
    for iid in item_ids:
        with db.get_conn() as conn:
            row = conn.execute("SELECT title, content, summary FROM items WHERE id=?", (iid,)).fetchone()
        if not row:
            continue
        try:
            s = ai_summary(key, model, row["title"], row["content"] or row["summary"] or "")
        except Exception as exc:
            log.warning("falha no resumo com IA (%s): %s", iid, exc)
            continue
        if s:
            with db.get_conn() as conn:
                conn.execute("UPDATE items SET summary=?, summary_ai=1 WHERE id=?", (s, iid))
            done += 1
    return done


def run_collection(trigger: str = "manual", source_ids: list[int] | None = None, fetch=http_get) -> dict:
    if not _run_lock.acquire(blocking=False):
        return {"status": "busy", "message": "Já existe uma coleta em andamento"}
    try:
        started = db.now_iso()
        with db.get_conn() as conn:
            q = "SELECT * FROM sources WHERE enabled = 1"
            params: list = []
            if source_ids:
                q = f"SELECT * FROM sources WHERE id IN ({','.join('?' * len(source_ids))})"
                params = list(source_ids)
            sources = [dict(r) for r in conn.execute(q, params).fetchall()]
            run_id = conn.execute("INSERT INTO runs(trigger, started_at) VALUES (?, ?)", (trigger, started)).lastrowid
        _state.update(running=True, progress=0, total=len(sources), current="Coletando fontes")

        results = []
        with ThreadPoolExecutor(max_workers=8) as pool:
            for src, res in zip(sources, pool.map(lambda s: collect_one(s, fetch), sources)):
                results.append((src, res))

        new_ids: list[int] = []
        log_lines = []
        errors = 0
        with db.get_conn() as conn:
            for src, (n, status, ids) in results:
                new_ids += ids
                if status.startswith("erro"):
                    errors += 1
                log_lines.append(f"{src['name']}: {status}")
                conn.execute("UPDATE sources SET last_fetched=?, last_status=? WHERE id=?", (db.now_iso(), status, src["id"]))

        settings = db.get_settings()
        ai_done = 0
        if settings.get("ai_summaries") == "true" and settings.get("anthropic_api_key") and new_ids:
            _state["current"] = "Gerando resumos com IA"
            limit = int(settings.get("ai_max_per_run") or 40)
            ai_done = summarize_with_ai(new_ids[:limit], settings)
            log_lines.append(f"Resumos com IA gerados: {ai_done}")

        cleanup_old(int(settings.get("retention_days") or 0))
        with db.get_conn() as conn:
            conn.execute(
                "UPDATE runs SET finished_at=?, new_items=?, errors=?, log=? WHERE id=?",
                (db.now_iso(), len(new_ids), errors, "\n".join(log_lines), run_id),
            )
        return {"status": "ok", "run_id": run_id, "sources": len(sources), "new_items": len(new_ids), "errors": errors, "ai_summaries": ai_done}
    finally:
        _state.update(running=False, current="")
        _run_lock.release()


def cleanup_old(days: int) -> int:
    if days <= 0:
        return 0
    limit = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    with db.get_conn() as conn:
        cur = conn.execute("DELETE FROM items WHERE starred = 0 AND fetched_at < ?", (limit,))
        return cur.rowcount

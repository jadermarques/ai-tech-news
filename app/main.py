"""Servidor web (FastAPI) do agregador de notícias de IA e tecnologia."""
from __future__ import annotations

import json
import logging
import os
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import collector, db, exporter, scheduler
from .categorize import ALL_CATEGORIES
from .sources_seed import SEED_SOURCES
from .summarize import ai_digest, simple_digest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
STATIC = Path(__file__).resolve().parent / "static"
SOURCE_TYPES = ["rss", "youtube", "site"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    if os.environ.get("NEWS_DISABLE_SCHEDULER") != "1":
        scheduler.start()
    yield
    scheduler.shutdown()


app = FastAPI(title="AI Tech News", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


# ------------------------------------------------------------------ meta

@app.get("/api/meta")
def meta():
    with db.get_conn() as conn:
        groups = [r[0] for r in conn.execute("SELECT DISTINCT group_name FROM sources ORDER BY group_name")]
        used = [r[0] for r in conn.execute("SELECT DISTINCT category FROM items WHERE category IS NOT NULL")]
    cats = ALL_CATEGORIES + [c for c in used if c not in ALL_CATEGORIES]
    return {"categories": cats, "groups": groups, "types": SOURCE_TYPES}


# ------------------------------------------------------------------ fontes

class SourceIn(BaseModel):
    name: str = Field(min_length=1)
    url: str = Field(min_length=3)
    type: str = "rss"
    group_name: str = "Outros"
    category: str | None = None
    language: str = "en"
    enabled: bool = True
    max_items: int = 20
    notes: str = ""


def _normalize_source(s: SourceIn) -> dict:
    d = s.model_dump()
    if d["type"] not in SOURCE_TYPES:
        raise HTTPException(400, "Tipo inválido (use rss, youtube ou site)")
    d["category"] = d["category"] or None
    d["max_items"] = max(1, min(int(d["max_items"]), 200))
    if d["type"] == "youtube":
        try:
            d["url"] = collector.resolve_youtube(d["url"])
        except Exception:
            pass  # resolve na hora da coleta
    return d


@app.get("/api/sources")
def list_sources():
    with db.get_conn() as conn:
        rows = conn.execute(
            """SELECT s.*, (SELECT COUNT(*) FROM items i WHERE i.source_id = s.id) AS item_count
               FROM sources s ORDER BY group_name, name"""
        ).fetchall()
    return [dict(r) for r in rows]


@app.post("/api/sources")
def create_source(s: SourceIn):
    d = _normalize_source(s)
    with db.get_conn() as conn:
        if conn.execute("SELECT 1 FROM sources WHERE url=?", (d["url"],)).fetchone():
            raise HTTPException(409, "Já existe uma fonte com essa URL")
        new_id = db.insert_source(conn, d)
    return {"id": new_id}


@app.put("/api/sources/{sid}")
def update_source(sid: int, s: SourceIn):
    d = _normalize_source(s)
    with db.get_conn() as conn:
        cur = conn.execute(
            """UPDATE sources SET name=?, url=?, type=?, group_name=?, category=?, language=?, enabled=?, max_items=?, notes=?
               WHERE id=?""",
            (d["name"], d["url"], d["type"], d["group_name"], d["category"], d["language"], int(d["enabled"]),
             d["max_items"], d["notes"], sid),
        )
        if not cur.rowcount:
            raise HTTPException(404, "Fonte não encontrada")
    return {"ok": True}


@app.patch("/api/sources/{sid}")
def toggle_source(sid: int, enabled: bool = Body(..., embed=True)):
    with db.get_conn() as conn:
        conn.execute("UPDATE sources SET enabled=? WHERE id=?", (int(enabled), sid))
    return {"ok": True}


@app.delete("/api/sources/{sid}")
def delete_source(sid: int, delete_items: bool = False):
    with db.get_conn() as conn:
        if delete_items:
            conn.execute("DELETE FROM items WHERE source_id=?", (sid,))
        else:
            conn.execute("UPDATE items SET source_id=NULL WHERE source_id=?", (sid,))
        conn.execute("DELETE FROM sources WHERE id=?", (sid,))
    return {"ok": True}


@app.post("/api/sources/test")
def test_source(s: SourceIn):
    """Busca a fonte sem salvar nada, para conferir se funciona."""
    d = _normalize_source(s)
    try:
        items = collector.fetch_source(d)
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    return {"ok": True, "url": d["url"], "count": len(items), "sample": [{"title": i["title"], "url": i["url"], "published": i["published"]} for i in items[:5]]}


@app.get("/api/sources/export")
def export_sources():
    rows = list_sources()
    keys = ["name", "url", "type", "group_name", "category", "language", "enabled", "max_items", "notes"]
    data = [{k: r[k] for k in keys} for r in rows]
    return Response(json.dumps(data, ensure_ascii=False, indent=2), media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="fontes.json"'})


@app.post("/api/sources/import")
def import_sources(data: list[dict] = Body(...)):
    added = 0
    with db.get_conn() as conn:
        for s in data:
            if not s.get("name") or not s.get("url"):
                continue
            if conn.execute("SELECT 1 FROM sources WHERE url=?", (s["url"],)).fetchone():
                continue
            db.insert_source(conn, s)
            added += 1
    return {"added": added}


@app.post("/api/sources/restore-defaults")
def restore_defaults():
    """Recoloca as fontes pré-cadastradas que tiverem sido removidas (não altera as existentes)."""
    return import_sources(SEED_SOURCES)


# ------------------------------------------------------------------ itens e filtros

class Filters(BaseModel):
    period: str | None = "7d"          # 24h, 3d, 7d, 30d, all, custom
    date_from: str | None = None
    date_to: str | None = None
    categories: list[str] = []
    source_ids: list[int] = []
    groups: list[str] = []
    types: list[str] = []
    q: str | None = None
    unread: bool = False
    starred: bool = False
    ids: list[int] = []


def _where(f: Filters) -> tuple[str, list]:
    conds, params = [], []
    date_expr = "COALESCE(i.published, i.fetched_at)"
    if f.ids:
        conds.append(f"i.id IN ({','.join('?' * len(f.ids))})")
        params += f.ids
    if f.period and f.period not in ("all", "custom"):
        units = {"h": "hours", "d": "days"}
        n, u = int(f.period[:-1]), f.period[-1]
        since = datetime.now(timezone.utc) - timedelta(**{units[u]: n})
        conds.append(f"{date_expr} >= ?")
        params.append(since.replace(microsecond=0).isoformat())
    if f.period == "custom":
        if f.date_from:
            conds.append(f"substr({date_expr},1,10) >= ?")
            params.append(f.date_from[:10])
        if f.date_to:
            conds.append(f"substr({date_expr},1,10) <= ?")
            params.append(f.date_to[:10])
    if f.categories:
        conds.append(f"i.category IN ({','.join('?' * len(f.categories))})")
        params += f.categories
    if f.source_ids:
        conds.append(f"i.source_id IN ({','.join('?' * len(f.source_ids))})")
        params += f.source_ids
    if f.groups:
        conds.append(f"s.group_name IN ({','.join('?' * len(f.groups))})")
        params += f.groups
    if f.types:
        conds.append(f"s.type IN ({','.join('?' * len(f.types))})")
        params += f.types
    if f.q:
        for term in f.q.split():
            conds.append("(i.title LIKE ? OR i.summary LIKE ? OR i.tags LIKE ?)")
            params += [f"%{term}%"] * 3
    if f.unread:
        conds.append("i.is_read = 0")
    if f.starred:
        conds.append("i.starred = 1")
    return ("WHERE " + " AND ".join(conds)) if conds else "", params


BASE_SELECT = """SELECT i.id, i.source_id, i.title, i.url, i.author, i.published, i.fetched_at, i.summary, i.summary_ai,
       i.category, i.tags, i.is_read, i.starred, s.name AS source_name, s.group_name AS source_group, s.type AS source_type
       FROM items i LEFT JOIN sources s ON s.id = i.source_id"""


def query_items(f: Filters, limit: int | None = None, offset: int = 0, sort: str = "date") -> tuple[list[dict], int]:
    where, params = _where(f)
    order = {"date": "COALESCE(i.published, i.fetched_at) DESC", "source": "s.name, COALESCE(i.published, i.fetched_at) DESC",
             "category": "i.category, COALESCE(i.published, i.fetched_at) DESC"}.get(sort, "COALESCE(i.published, i.fetched_at) DESC")
    with db.get_conn() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM items i LEFT JOIN sources s ON s.id=i.source_id {where}", params).fetchone()[0]
        sql = f"{BASE_SELECT} {where} ORDER BY {order}"
        p = list(params)
        if limit:
            sql += " LIMIT ? OFFSET ?"
            p += [limit, offset]
        rows = conn.execute(sql, p).fetchall()
    return [db.row_to_item(r) for r in rows], total


@app.post("/api/items/search")
def search_items(f: Filters, limit: int = Query(100, le=1000), offset: int = 0, sort: str = "date"):
    items, total = query_items(f, limit, offset, sort)
    return {"total": total, "items": items}


@app.post("/api/items/stats")
def stats(f: Filters):
    where, params = _where(f)
    join = "FROM items i LEFT JOIN sources s ON s.id=i.source_id"
    with db.get_conn() as conn:
        def grp(col):
            return [dict(r) for r in conn.execute(
                f"SELECT {col} AS key, COUNT(*) AS n {join} {where} GROUP BY {col} ORDER BY n DESC", params)]
        total = conn.execute(f"SELECT COUNT(*) {join} {where}", params).fetchone()[0]
        unread = conn.execute(f"SELECT COUNT(*) {join} {where} {'AND' if where else 'WHERE'} i.is_read=0", params).fetchone()[0]
        by_day = [dict(r) for r in conn.execute(
            f"SELECT substr(COALESCE(i.published,i.fetched_at),1,10) AS key, COUNT(*) AS n {join} {where} GROUP BY key ORDER BY key DESC LIMIT 31",
            params)]
        by_source = [dict(r) for r in conn.execute(
            f"SELECT s.id AS id, COALESCE(s.name,'(fonte removida)') AS key, COUNT(*) AS n {join} {where} GROUP BY s.id ORDER BY n DESC", params)]
        return {"total": total, "unread": unread, "by_category": grp("i.category"), "by_group": grp("s.group_name"),
                "by_type": grp("s.type"), "by_source": by_source, "by_day": by_day}


class ItemPatch(BaseModel):
    is_read: bool | None = None
    starred: bool | None = None
    category: str | None = None


@app.patch("/api/items/{iid}")
def patch_item(iid: int, p: ItemPatch):
    sets, vals = [], []
    for k, v in p.model_dump(exclude_none=True).items():
        sets.append(f"{k}=?")
        vals.append(int(v) if isinstance(v, bool) else v)
    if sets:
        with db.get_conn() as conn:
            conn.execute(f"UPDATE items SET {', '.join(sets)} WHERE id=?", (*vals, iid))
    return {"ok": True}


class Bulk(BaseModel):
    ids: list[int]
    action: str  # read, unread, star, unstar, delete


@app.post("/api/items/bulk")
def bulk(b: Bulk):
    actions = {"read": "UPDATE items SET is_read=1", "unread": "UPDATE items SET is_read=0",
               "star": "UPDATE items SET starred=1", "unstar": "UPDATE items SET starred=0", "delete": "DELETE FROM items"}
    if b.action not in actions or not b.ids:
        raise HTTPException(400, "Ação inválida")
    with db.get_conn() as conn:
        conn.execute(f"{actions[b.action]} WHERE id IN ({','.join('?' * len(b.ids))})", b.ids)
    return {"ok": True, "count": len(b.ids)}


@app.post("/api/items/summarize")
def summarize_items(ids: list[int] = Body(..., embed=True)):
    s = db.get_settings()
    if not s.get("anthropic_api_key"):
        raise HTTPException(400, "Configure a chave da API da Anthropic em Configurações para usar resumos com IA")
    done = collector.summarize_with_ai(ids[:100], s)
    return {"summarized": done}


# ------------------------------------------------------------------ resumo do período e exportação

class DigestReq(BaseModel):
    filters: Filters
    use_ai: bool = False


@app.post("/api/digest")
def digest(r: DigestReq):
    items, _ = query_items(r.filters, limit=300)
    if not items:
        return {"markdown": "_Nenhum item para resumir._", "ai": False}
    s = db.get_settings()
    if r.use_ai:
        if not s.get("anthropic_api_key"):
            raise HTTPException(400, "Configure a chave da API da Anthropic para gerar o resumo com IA")
        try:
            return {"markdown": ai_digest(s["anthropic_api_key"], s["anthropic_model"], items), "ai": True}
        except Exception as exc:
            raise HTTPException(502, f"Falha ao chamar a API da Anthropic: {exc}")
    return {"markdown": simple_digest(items), "ai": False}


class ExportReq(BaseModel):
    format: str = "md"
    filters: Filters
    digest: str | None = None
    title: str = "Notícias de IA e Tecnologia"
    mark_read: bool = False


@app.post("/api/export")
def export(r: ExportReq):
    if r.format not in exporter.EXPORTERS:
        raise HTTPException(400, "Formato inválido")
    items, _ = query_items(r.filters)
    if not items:
        raise HTTPException(400, "Nenhum item para exportar com esses filtros/seleção")
    fn, mime = exporter.EXPORTERS[r.format]
    data = fn(items, r.digest, r.title) if r.format in ("md", "pdf") else fn(items)
    if r.mark_read:
        bulk(Bulk(ids=[i["id"] for i in items], action="read"))
    name = f"noticias-ia-{datetime.now().strftime('%Y%m%d-%H%M')}.{r.format}"
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}"'})


# ------------------------------------------------------------------ coleta, execuções e configurações

@app.post("/api/collect")
def collect(source_ids: list[int] | None = Body(None, embed=True)):
    if collector.run_state()["running"]:
        return JSONResponse({"status": "busy"}, status_code=409)
    threading.Thread(target=collector.run_collection, kwargs={"trigger": "manual", "source_ids": source_ids}, daemon=True).start()
    return {"status": "started"}


@app.get("/api/collect/status")
def collect_status():
    st = collector.run_state()
    with db.get_conn() as conn:
        last = conn.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 1").fetchone()
    st["last_run"] = dict(last) if last else None
    st["next_run"] = scheduler.next_run()
    return st


@app.get("/api/runs")
def runs(limit: int = 30):
    with db.get_conn() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,))]


def _mask(s: dict) -> dict:
    out = dict(s)
    out.pop("seeded", None)
    key = out.get("anthropic_api_key") or ""
    out["anthropic_api_key"] = ("••••" + key[-4:]) if key else ""
    out["has_api_key"] = bool(key)
    return out


@app.get("/api/settings")
def get_settings():
    return _mask(db.get_settings())


@app.put("/api/settings")
def put_settings(values: dict = Body(...)):
    key = values.get("anthropic_api_key")
    if key is not None and key.startswith("••••"):
        values.pop("anthropic_api_key")  # não sobrescreve com o valor mascarado
    db.save_settings(values)
    scheduler.reschedule()
    return _mask(db.get_settings())

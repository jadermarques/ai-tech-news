"""Linha de comando: coleta sem abrir a interface (útil para agendar no cron / Agendador de Tarefas).

Uso:
    python -m app.cli collect          # coleta todas as fontes ativas
    python -m app.cli export md        # exporta os itens dos últimos 7 dias (md, pdf, csv ou json)
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

from . import db, exporter
from .collector import run_collection


def main(argv: list[str]) -> int:
    db.init_db()
    cmd = argv[1] if len(argv) > 1 else "collect"
    if cmd == "collect":
        res = run_collection(trigger="linha de comando")
        print(res)
        return 0
    if cmd == "export":
        from .main import Filters, query_items

        fmt = argv[2] if len(argv) > 2 else "md"
        period = argv[3] if len(argv) > 3 else "7d"
        items, _ = query_items(Filters(period=period))
        fn, _mime = exporter.EXPORTERS[fmt]
        data = fn(items)
        out = db.DATA_DIR / "exports" / f"noticias-ia-{datetime.now():%Y%m%d-%H%M}.{fmt}"
        out.parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_bytes(data)
        print(f"{len(items)} itens exportados para {out}")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))

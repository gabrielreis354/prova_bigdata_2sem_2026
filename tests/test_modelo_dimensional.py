"""Executa o DDL e a consulta analítica sobre a amostra, em SQLite (biblioteca padrão)."""
import sqlite3
from datetime import datetime, timezone

from conftest import RAIZ

MARCA = "-- CONSULTA ANALÍTICA"


def test_ddl_e_consulta(eventos, produtos):
    ddl, consulta = (RAIZ / "docs" / "modelo-dimensional.sql").read_text("utf-8").split(MARCA)
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(ddl)
    db.executemany("INSERT INTO dim_produto VALUES (:product_id, :title, :category, :brand, :price)", produtos)
    tipos = {"view": (1, 1), "add_to_cart": (2, 2), "purchase": (3, 3)}
    db.executemany("INSERT INTO dim_tipo_evento VALUES (?, ?, ?)",
                   [(chave, nome, etapa) for nome, (chave, etapa) in tipos.items()])
    db.executemany("INSERT INTO dim_usuario VALUES (?, ?)",
                   [(u, u % 10) for u in {e["user_id"] for e in eventos}])
    for e in eventos:
        d = datetime.fromtimestamp(e["ts"], timezone.utc)
        chave = int(d.strftime("%Y%m%d"))
        db.execute("INSERT OR IGNORE INTO dim_data VALUES (?, ?, ?, ?, ?)",
                   (chave, d.date().isoformat(), d.year, d.month, d.day))
        db.execute("INSERT INTO fato_evento VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)",
                   (e["event_id"], chave, e["user_id"], e["product_id"], tipos[e["event_type"]][0],
                    e["ts"], e["price"], e["price"] if e["event_type"] == "purchase" else 0))
    linhas = db.execute(consulta.split("\n", 1)[1]).fetchall()
    assert {l[2] for l in linhas} == {p["category"] for p in produtos}
    assert sum(l[3] for l in linhas) == sum(e["event_type"] == "view" for e in eventos)
    assert round(sum(l[6] for l in linhas), 2) == 1816.26

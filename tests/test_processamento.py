"""wordcount, stream, rdd e sql: a referência é recalculada em Python puro."""
import json
from collections import Counter, defaultdict
from decimal import Decimal

import pytest

from conftest import AMOSTRA, estagio, executar


def csv(cabecalho, linhas):
    return "".join(f"{l}\n" for l in [cabecalho, *linhas])


def test_wordcount(tmp_path):
    palavras = Counter((AMOSTRA / "titles.txt").read_text("utf-8").split())
    esperado = sorted(palavras.items(), key=lambda kv: (-kv[1], kv[0]))
    obtido = estagio("wordcount", AMOSTRA / "titles.txt", tmp_path / "wordcount.csv")
    assert obtido == csv("word,count", [f"{w},{c}" for w, c in esperado])


def test_wordcount_preserva_caixa_e_escapa_virgula(tmp_path):
    (tmp_path / "t.txt").write_text('Fone  fone\n\ta,b\n', "utf-8")
    obtido = estagio("wordcount", tmp_path / "t.txt", tmp_path / "w.csv")
    assert obtido == 'word,count\nFone,1\n"a,b",1\nfone,1\n'


def test_stream(tmp_path, eventos):
    esperado = sorted(Counter(e["event_type"] for e in eventos).items())
    obtido = estagio("stream", AMOSTRA / "events.jsonl", tmp_path / "event_counts.csv")
    assert obtido == csv("event_type,count", [f"{t},{c}" for t, c in esperado])


def test_stream_usa_varios_micro_lotes(tmp_path):
    r = executar("stream", "--input", AMOSTRA / "events.jsonl", "--output", tmp_path / "c.csv")
    assert r.returncode == 0, r.stderr[-3000:]
    assert "micro-lotes processados: 6" in r.stderr


def test_stream_linha_corrompida_falha(tmp_path):
    (tmp_path / "e.jsonl").write_text('{"event_type":"view"}\nlixo\n', "utf-8")
    r = executar("stream", "--input", tmp_path / "e.jsonl", "--output", tmp_path / "c.csv")
    assert r.returncode != 0


def test_rdd(tmp_path, eventos):
    receita = defaultdict(Decimal)
    for e in eventos:
        if e["event_type"] == "purchase":
            receita[e["user_id"]] += Decimal(str(e["price"]))
    obtido = estagio("rdd", AMOSTRA / "events.jsonl", tmp_path / "revenue_by_user.csv")
    assert obtido == csv("user_id,revenue", [f"{u},{v:.2f}" for u, v in sorted(receita.items())])


def test_rdd_ordena_usuario_como_numero(tmp_path):
    linhas = [{"user_id": u, "event_type": "purchase", "price": 0.1} for u in (10, 9, 10, 10)]
    (tmp_path / "e.jsonl").write_text("".join(json.dumps(l) + "\n" for l in linhas), "utf-8")
    obtido = estagio("rdd", tmp_path / "e.jsonl", tmp_path / "r.csv")
    assert obtido == "user_id,revenue\n9,0.10\n10,0.30\n"


def test_sql(tmp_path, eventos, produtos):
    categoria = {p["product_id"]: p["category"] for p in produtos}
    receita = defaultdict(Decimal)
    for e in eventos:
        if e["event_type"] == "purchase":
            receita[categoria[e["product_id"]]] += Decimal(str(e["price"]))
    obtido = estagio("sql", AMOSTRA, tmp_path / "revenue_by_category.csv")
    assert obtido == csv("category,revenue", [f"{c},{v:.2f}" for c, v in sorted(receita.items())])


def test_sql_sem_arquivos_falha(tmp_path):
    r = executar("sql", "--input", tmp_path, "--output", tmp_path / "s.csv")
    assert r.returncode != 0

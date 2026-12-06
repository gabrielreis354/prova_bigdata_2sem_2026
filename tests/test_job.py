"""Job de silver/quarentena/gold executado localmente, como no Glue (spark-submit)."""
import json
import subprocess
from collections import Counter

import pandas as pd
import pytest

from conftest import AMOSTRA, RAIZ, estagio

JOB = RAIZ / "aws-lab" / "job" / "job.py"


def rodar(entrada, saida, *extras):
    return subprocess.run(
        ["spark-submit", str(JOB), "--input", str(entrada), "--output", str(saida), *extras],
        capture_output=True, text=True, timeout=300,
    )


def tabela(saida, caminho):
    return pd.read_parquet(saida / caminho)


def quarentena(saida, base):
    arquivos = (saida / "quarentena" / base).glob("part-*")
    return [json.loads(l) for a in arquivos for l in a.read_text("utf-8").splitlines()]


def evento(i, **mudancas):
    base = {"event_id": f"e{i}", "user_id": 1, "product_id": 1, "event_type": "purchase",
            "price": 10.5, "ts": 1704067200 + i}
    base.update(mudancas)
    return json.dumps(base)


EVENTOS = {  # linha -> motivo esperado (None = aprovada)
    evento(1): None,
    evento(2, event_type="view"): None,
    "isto nao e json": "linha_ilegivel",
    evento(3, user_id=None): "campo_nulo",
    evento(4, price="abc"): "tipo_invalido",
    evento(5, user_id=1.5): "tipo_invalido",
    evento(6, ts="ontem"): "tipo_invalido",
    evento(7, event_type="refund"): "event_type_invalido",
    evento(8, price=0): "preco_invalido",
    evento(9, price=-3): "preco_invalido",
    evento(10, price="NaN"): "preco_invalido",
    evento(1, ts=1704999999): "duplicado",
    evento(11, product_id=999): "produto_inexistente",
    evento(12, event_id=""): "id_vazio",
    evento(13, event_id="  "): "id_vazio",
}


def produto(pid, **mudancas):
    base = {"product_id": pid, "category": "livros", "brand": "b", "price": 10.0, "title": "t"}
    base.update(mudancas)
    return base


PRODUTOS = [produto(1), produto(1), produto(2, category=None), produto(3, price=-1.0)]

REVIEWS = {
    '{"review_id":"r1","product_id":1,"rating":5,"text":"bem"}': None,
    '{"review_id":"r2","product_id":1,"rating":6,"text":"bem"}': "rating_invalido",
    '{"review_id":"r3","product_id":1,"rating":3,"text":"  "}': "texto_vazio",
    '{"review_id":"r4","product_id":1,"text":"x"}': "campo_nulo",
    '{"review_id":"r1","product_id":1,"rating":5,"text":"outro"}': "duplicado",
    "{quebrado": "linha_ilegivel",
    '{"review_id":"","product_id":1,"rating":4,"text":"bem"}': "id_vazio",
    '{"review_id":"r5","product_id":999,"rating":4,"text":"bem"}': "produto_inexistente",
}


@pytest.fixture(scope="module")
def sujo(tmp_path_factory):
    d = tmp_path_factory.mktemp("sujo")
    entrada, saida = d / "raw", d / "out"
    entrada.mkdir()
    (entrada / "events.jsonl").write_text("".join(l + "\n" for l in EVENTOS), "utf-8")
    pd.DataFrame(PRODUTOS).to_parquet(entrada / "products.parquet", index=False)
    (entrada / "reviews.jsonl").write_text("".join(l + "\n" for l in REVIEWS), "utf-8")
    # o Glue acrescenta argumentos próprios, que o job precisa ignorar
    r = rodar(entrada, saida, "--JOB_NAME", "x", "--enable-metrics", "true")
    assert r.returncode == 0, r.stderr[-3000:]
    return saida, r.stdout


@pytest.mark.parametrize("base,casos", [("events", EVENTOS), ("reviews", REVIEWS)])
def test_cada_linha_vai_para_silver_ou_quarentena_com_o_motivo(sujo, base, casos):
    saida, _ = sujo
    rejeitadas = {l["original"]: l["motivo"] for l in quarentena(saida, base)}
    assert rejeitadas == {linha: m for linha, m in casos.items() if m}
    assert len(tabela(saida, f"silver/{base}")) + len(rejeitadas) == len(casos)


def test_duplicata_mantem_o_primeiro_por_ts(sujo):
    eventos = tabela(sujo[0], "silver/events")
    assert eventos.set_index("event_id").loc["e1", "ts"] == 1704067201


def test_produtos_rejeitados(sujo):
    motivos = Counter(l["motivo"] for l in quarentena(sujo[0], "products"))
    assert motivos == {"duplicado": 1, "campo_nulo": 1, "preco_invalido": 1}
    assert len(tabela(sujo[0], "silver/products")) == 1


def test_resumo_impresso_fecha_a_conta(sujo):
    assert f"events: raw={len(EVENTOS)} silver=2 quarentena={len(EVENTOS) - 2}" in sujo[1]


@pytest.fixture(scope="module")
def limpo(tmp_path_factory):
    saida = tmp_path_factory.mktemp("limpo")
    r = rodar(AMOSTRA, saida)
    assert r.returncode == 0, r.stderr[-3000:]
    return saida


def test_receita_da_gold_igual_ao_estagio_sql(limpo, tmp_path):
    esperado = estagio("sql", AMOSTRA, tmp_path / "r.csv")
    gold = tabela(limpo, "gold/receita_por_categoria").sort_values("category")
    obtido = "category,revenue\n" + "".join(f"{l.category},{l.revenue:.2f}\n" for l in gold.itertuples())
    assert obtido == esperado


def test_funil(limpo, eventos):
    funil = tabela(limpo, "gold/funil_categoria_mes")
    tipos = Counter(e["event_type"] for e in eventos)
    assert funil[["visualizacoes", "carrinhos", "compras"]].sum().tolist() == [
        tipos["view"], tipos["add_to_cart"], tipos["purchase"]]
    linha = funil.iloc[0]
    assert float(linha.compras_por_100_views) == round(100 * linha.compras / linha.visualizacoes, 2)


def test_duas_organizacoes_da_mesma_tabela_sem_user_id(limpo, eventos):
    plana = tabela(limpo, "gold/eventos_sem_particao")
    particionada = tabela(limpo, "gold/eventos_por_mes")
    assert len(plana) == len(particionada) == len(eventos)
    assert sorted(plana.columns) == sorted(particionada.columns)
    assert "user_id" not in plana.columns
    assert [p.name for p in (limpo / "gold" / "eventos_por_mes").glob("ano_mes=*")] == ["ano_mes=2024-01"]


def test_mesmo_product_id_escrito_de_formas_diferentes_e_duplicata(tmp_path):
    entrada, saida = tmp_path / "raw", tmp_path / "out"
    entrada.mkdir()
    linhas = [evento(i, product_id=7, price=10) for i in (1, 2, 3)]
    (entrada / "events.jsonl").write_text("".join(l + "\n" for l in linhas), "utf-8")
    pd.DataFrame([produto("7"), produto("007")]).to_parquet(entrada / "products.parquet", index=False)
    (entrada / "reviews.jsonl").write_text(
        '{"review_id":"r1","product_id":7,"rating":5,"text":"bem"}\n', "utf-8")
    r = rodar(entrada, saida)
    assert r.returncode == 0, r.stderr[-3000:]
    assert tabela(saida, "silver/products").product_id.tolist() == [7]
    assert [l["motivo"] for l in quarentena(saida, "products")] == ["duplicado"]
    assert len(tabela(saida, "silver/events")) == len(linhas)
    assert float(tabela(saida, "gold/receita_por_categoria").revenue.sum()) == 30.0


# a classificação duplica as linhas do raw, como faria um join defeituoso
CONFERENCIA = """
import sys
sys.path.insert(0, sys.argv[1])
import job
from pyspark.sql import SparkSession, functions as F
spark = SparkSession.builder.getOrCreate()
bruto = spark.range(3).select(F.col("id").cast("string").alias("original"))
duplicado = bruto.union(bruto).withColumn("motivo", F.lit(None).cast("string"))
job.gravar_silver(spark, sys.argv[2], "x", bruto, duplicado, ["original"])
"""


def test_conferencia_compara_com_o_raw(tmp_path):
    script = tmp_path / "conferencia.py"
    script.write_text(CONFERENCIA, "utf-8")
    r = subprocess.run(["spark-submit", str(script), str(JOB.parent), str(tmp_path / "out")],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode != 0
    # o spark-submit entrega o erro do Python no stdout
    assert "contagem não fecha (raw=3 silver=6 quarentena=0)" in r.stdout + r.stderr


def test_entrada_ausente_falha(tmp_path):
    assert rodar(tmp_path / "nada", tmp_path / "out").returncode != 0

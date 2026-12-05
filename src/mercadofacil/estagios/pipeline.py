"""Pipeline integrado: reaproveita os estágios e consolida o resumo."""
import json
import tempfile
from collections import Counter
from pathlib import Path

from mercadofacil.estagios import dw, ml, nlp, nosql, rdd, sql, stream, viz, wordcount
from mercadofacil.saida import gravar_json, ler_csv


def executar(entrada, saida):
    with tempfile.TemporaryDirectory() as base:
        tmp = Path(base)
        wordcount.executar(entrada / "titles.txt", tmp / "wordcount.csv")
        stream.executar(entrada / "events.jsonl", tmp / "event_counts.csv")
        nosql.executar(entrada / "products.json", tmp / "catalog_query.json")
        rdd.executar(entrada / "events.jsonl", tmp / "revenue_by_user.csv")
        sql.executar(entrada, tmp / "revenue_by_category.csv")
        ml.executar(entrada / "features.parquet", tmp / "ml_metrics.json")
        nlp.executar(entrada / "reviews.jsonl", tmp / "sentiment.csv")
        dw.executar(tmp / "revenue_by_category.csv", tmp / "top_categories.csv")
        viz.executar(tmp / "top_categories.csv", tmp / "dashboard_dataset.csv")
        gravar_json(saida, _resumir(tmp))


def _resumir(tmp: Path) -> dict:
    ler_json = lambda nome: json.loads((tmp / nome).read_text("utf-8"))
    eventos = ler_csv(tmp / "event_counts.csv", ["event_type", "count"])
    usuarios = ler_csv(tmp / "revenue_by_user.csv", ["user_id", "revenue"])
    ranking = [l["category"] for l in ler_csv(tmp / "top_categories.csv", ["category", "revenue", "rank"])]
    sentimentos = Counter(
        l["sentiment"] for l in ler_csv(tmp / "sentiment.csv", ["review_id", "tokens", "sentiment"])
    )
    return {
        "event_counts": {l["event_type"]: int(l["count"]) for l in eventos},
        "products_por_categoria": ler_json("catalog_query.json"),
        "usuarios_com_receita": len(usuarios),
        "categorias_ranqueadas": ranking,
        "top_category": ranking[0] if ranking else None,
        "ml_accuracy": ler_json("ml_metrics.json")["accuracy"],
        "sentiment_counts": {s: sentimentos[s] for s in ("neg", "neu", "pos")},
    }

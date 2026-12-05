"""Receita por usuário com a API de RDD."""
import json
from decimal import Decimal
from operator import add

from mercadofacil.saida import duas_casas, gravar_csv
from mercadofacil.spark import sessao


def executar(entrada, saida):
    receita = (
        sessao().sparkContext.textFile(str(entrada))
        .filter(str.strip)
        .map(json.loads)
        .filter(lambda e: e["event_type"] == "purchase")
        .map(lambda e: (int(e["user_id"]), Decimal(str(e["price"]))))  # soma decimal exata
        .reduceByKey(add)
        .sortByKey()
    )
    gravar_csv(saida, ["user_id", "revenue"], [(u, duas_casas(v)) for u, v in receita.collect()])

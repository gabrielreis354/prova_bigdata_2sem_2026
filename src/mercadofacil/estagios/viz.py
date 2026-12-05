"""Dataset do dashboard: participação de cada categoria na receita do ranking."""
from decimal import Decimal

from mercadofacil.saida import duas_casas, gravar_csv, ler_csv


def executar(entrada, saida):
    cabecalho = ["category", "revenue", "rank"]
    linhas = sorted(ler_csv(entrada, cabecalho), key=lambda l: int(l["rank"]))
    total = sum(Decimal(l["revenue"]) for l in linhas)
    if linhas and total == 0:
        raise ValueError("receita total zero: participação indefinida")
    gravar_csv(
        saida,
        [*cabecalho, "pct_share"],
        [
            (l["category"], duas_casas(Decimal(l["revenue"])), int(l["rank"]),
             duas_casas(float(l["revenue"]) / float(total) * 100))
            for l in linhas
        ],
    )

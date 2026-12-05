"""Contagem de palavras com as fases do MapReduce explícitas sobre RDD."""
from collections import Counter

from mercadofacil.saida import gravar_csv
from mercadofacil.spark import sessao

REDUTORES = 4


def mapear(linha):
    return [(palavra, 1) for palavra in linha.split()]


def somar_por_chave(pares):
    """Soma os valores de cada chave dentro de uma partição (combiner e reducer)."""
    total = Counter()
    for chave, valor in pares:
        total[chave] += valor
    return iter(total.items())


def executar(entrada, saida):
    linhas = sessao().sparkContext.textFile(str(entrada))
    mapeado = linhas.flatMap(mapear)                      # map
    combinado = mapeado.mapPartitions(somar_por_chave)    # combine
    embaralhado = combinado.partitionBy(REDUTORES)        # shuffle por chave
    reduzido = embaralhado.mapPartitions(somar_por_chave)  # reduce
    contagem = sorted(reduzido.collect(), key=lambda par: (-par[1], par[0]))
    gravar_csv(saida, ["word", "count"], contagem)

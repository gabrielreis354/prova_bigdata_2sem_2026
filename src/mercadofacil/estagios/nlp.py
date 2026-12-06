"""Sentimento por léxico, aplicado em paralelo sobre um DataFrame."""
from pyspark.sql import functions as F

from mercadofacil.saida import gravar_csv
from mercadofacil.spark import sessao

POSITIVOS = frozenset(
    "excelente adorei recomendo otima rapida satisfeito perfeito funcionou bem gostei muito "
    "bastante super qualidade".split()
)
NEGATIVOS = frozenset("pessimo quebrou nao ruim defeito horrivel decepcionado fraco perda".split())


def analisar(texto):
    tokens = texto.split()
    saldo = sum(t in POSITIVOS for t in tokens) - sum(t in NEGATIVOS for t in tokens)
    return len(tokens), "pos" if saldo > 0 else "neg" if saldo < 0 else "neu"


def executar(entrada, saida):
    spark = sessao()  # a UDF exige uma sessão ativa
    analise = F.udf(analisar, "tokens INT, sentiment STRING")
    reviews = (
        spark.read.schema("review_id STRING, text STRING")
        .option("mode", "FAILFAST")
        .json(str(entrada))
    )
    sem_texto = reviews.filter(F.col("text").isNull()).select("review_id").orderBy("review_id").first()
    if sem_texto is not None:  # falhar antes, com o id, em vez de um erro dentro da UDF
        raise ValueError(f"review {sem_texto.review_id} sem o campo text")
    linhas = (
        reviews.select("review_id", analise("text").alias("a"))
        .select("review_id", "a.tokens", "a.sentiment")
        .orderBy("review_id")
        .collect()
    )
    gravar_csv(saida, ["review_id", "tokens", "sentiment"], linhas)

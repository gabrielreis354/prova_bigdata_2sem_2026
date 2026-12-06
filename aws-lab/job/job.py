"""ETL da MercadoFacil: raw -> silver (+ quarentena) -> gold.

Usa só PySpark, sem a biblioteca ``awsglue``, e só recursos presentes no Spark 3.3
(Glue 4.0). Roda no Glue ou localmente:

    spark-submit job.py --input <raiz do raw> --output <raiz de saída>
"""
import argparse

from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F

TIPOS_DE_EVENTO = ("view", "add_to_cart", "purchase")
DINHEIRO = "decimal(18,2)"
INTEIRO = r"^-?\d+$"

EVENTOS = ("event_id", "user_id", "product_id", "event_type", "price", "ts")
PRODUTOS = ("product_id", "category", "brand", "price", "title")
REVIEWS = ("review_id", "product_id", "rating", "text")


# ----------------------------------------------------------------- leitura ----
# Tudo é lido como texto: um valor inválido precisa ser detectado, não virar nulo.

def ler_jsonl(spark, caminho, campos):
    """Devolve a linha original, cada campo como texto e a marca de linha ilegível."""
    esquema = ", ".join(f"{c} STRING" for c in campos) + ", _corrompido STRING"
    opcoes = {"mode": "PERMISSIVE", "columnNameOfCorruptRecord": "_corrompido"}
    registro = F.from_json("value", esquema, opcoes)
    linhas = spark.read.text(caminho).select(F.col("value").alias("original"), registro.alias("r"))
    ilegivel = F.col("r").isNull() | F.col("r._corrompido").isNotNull()
    return linhas.select("original", ilegivel.alias("ilegivel"), *[F.col(f"r.{c}").alias(c) for c in campos])


def ler_parquet(spark, caminho, campos):
    dados = spark.read.parquet(caminho)
    original = F.to_json(F.struct(*campos), {"ignoreNullFields": "false"})
    return dados.select(
        original.alias("original"), F.lit(False).alias("ilegivel"),
        *[F.col(c).cast("string").alias(c) for c in campos],
    )


# ------------------------------------------------------------------ regras ----

def algum_nulo(campos):
    condicao = F.lit(False)
    for campo in campos:
        condicao = condicao | F.col(campo).isNull()
    return condicao


def nao_inteiro(campo):
    return ~F.col(campo).rlike(INTEIRO) | F.col(campo).cast("long").isNull()


def nao_numero(campo):
    return F.col(campo).cast("double").isNull()


def preco_invalido(campo):
    numero, valor = F.col(campo).cast("double"), F.col(campo).cast(DINHEIRO)
    return F.isnan(numero) | (numero <= 0) | valor.isNull() | (valor <= 0)


def vazio(campo):
    return F.col(campo).rlike(r"^\s*$")


def classificar(dados, regras):
    """Anota em ``motivo`` a primeira regra violada (nulo = aprovada)."""
    motivo = F.coalesce(*[F.when(condicao, F.lit(nome)) for nome, condicao in regras])
    return dados.withColumn("motivo", motivo)


def marcar_duplicados(dados, chave, ordem):
    """Entre as linhas aprovadas com a mesma chave, mantém a primeira segundo ``ordem``."""
    janela = Window.partitionBy(chave, F.col("motivo").isNull()).orderBy(*ordem)
    repetida = F.col("motivo").isNull() & (F.row_number().over(janela) > 1)
    return dados.withColumn("motivo", F.when(repetida, F.lit("duplicado")).otherwise(F.col("motivo")))


def marcar_sem_produto(dados, produtos_validos):
    """Rejeita linhas aprovadas cujo produto não está na silver de produtos."""
    catalogo = produtos_validos.select(F.col("product_id").alias("_produto"))
    juntos = dados.join(catalogo, dados["product_id"].cast("long") == catalogo["_produto"], "left")
    sem_produto = F.col("motivo").isNull() & F.col("_produto").isNull()
    return juntos.withColumn(
        "motivo", F.when(sem_produto, F.lit("produto_inexistente")).otherwise(F.col("motivo"))
    ).drop("_produto")


def classificar_produtos(dados):
    regras = [
        ("campo_nulo", algum_nulo(PRODUTOS)),
        ("tipo_invalido", nao_inteiro("product_id") | nao_numero("price")),
        ("preco_invalido", preco_invalido("price")),
    ]
    # a chave é o id convertido: "7" e "007" são o mesmo produto
    return marcar_duplicados(classificar(dados, regras), F.col("product_id").cast("long"), ["original"])


def classificar_eventos(dados, produtos_validos):
    regras = [
        ("linha_ilegivel", F.col("ilegivel")),
        ("campo_nulo", algum_nulo(EVENTOS)),
        ("id_vazio", vazio("event_id")),
        ("tipo_invalido", nao_inteiro("user_id") | nao_inteiro("product_id")
         | nao_inteiro("ts") | nao_numero("price")),
        ("event_type_invalido", ~F.col("event_type").isin(*TIPOS_DE_EVENTO)),
        ("preco_invalido", preco_invalido("price")),
    ]
    unicos = marcar_duplicados(
        classificar(dados, regras), "event_id", [F.col("ts").cast("long"), F.col("original")]
    )
    return marcar_sem_produto(unicos, produtos_validos)


def classificar_reviews(dados, produtos_validos):
    regras = [
        ("linha_ilegivel", F.col("ilegivel")),
        ("campo_nulo", algum_nulo(REVIEWS)),
        ("id_vazio", vazio("review_id")),
        ("tipo_invalido", nao_inteiro("product_id") | nao_inteiro("rating")),
        ("rating_invalido", ~F.col("rating").cast("long").between(1, 5)),
        ("texto_vazio", vazio("text")),
    ]
    unicos = marcar_duplicados(classificar(dados, regras), "review_id", ["original"])
    return marcar_sem_produto(unicos, produtos_validos)


# ------------------------------------------------------------------ silver ----

def gravar_silver(spark, saida, base, bruto, classificados, colunas):
    """Separa aprovados e rejeitados, grava e confere a conta contra o raw."""
    total = bruto.count()  # antes da classificação: um join não altera a referência
    classificados = classificados.persist()
    destino, rejeitos = f"{saida}/silver/{base}", f"{saida}/quarentena/{base}"
    classificados.filter("motivo IS NULL").select(*colunas).write.mode("overwrite").parquet(destino)
    classificados.filter("motivo IS NOT NULL").select("original", "motivo") \
        .write.mode("overwrite").json(rejeitos)
    classificados.unpersist()
    silver = spark.read.parquet(destino)
    aprovados = silver.count()
    rejeitados = spark.read.schema("original STRING, motivo STRING").json(rejeitos).count()
    print(f"{base}: raw={total} silver={aprovados} quarentena={rejeitados}")
    if aprovados + rejeitados != total:
        raise RuntimeError(f"{base}: contagem não fecha (raw={total} silver={aprovados} "
                           f"quarentena={rejeitados})")
    return silver


def construir_silver(spark, entrada, saida):
    bruto = ler_parquet(spark, f"{entrada}/products.parquet", PRODUTOS)
    produtos = gravar_silver(
        spark, saida, "products", bruto, classificar_produtos(bruto),
        [F.col("product_id").cast("long").alias("product_id"), "category", "brand",
         F.col("price").cast(DINHEIRO).alias("price"), "title"],
    )
    bruto = ler_jsonl(spark, f"{entrada}/events.jsonl", EVENTOS)
    eventos = gravar_silver(
        spark, saida, "events", bruto, classificar_eventos(bruto, produtos),
        ["event_id", F.col("user_id").cast("long").alias("user_id"),
         F.col("product_id").cast("long").alias("product_id"), "event_type",
         F.col("price").cast(DINHEIRO).alias("price"), F.col("ts").cast("long").alias("ts")],
    )
    bruto = ler_jsonl(spark, f"{entrada}/reviews.jsonl", REVIEWS)
    gravar_silver(
        spark, saida, "reviews", bruto, classificar_reviews(bruto, produtos),
        ["review_id", F.col("product_id").cast("long").alias("product_id"),
         F.col("rating").cast("int").alias("rating"), "text"],
    )
    return eventos, produtos


# -------------------------------------------------------------------- gold ----

def construir_gold(saida, eventos, produtos):
    # sem user_id: nenhuma pergunta da gold precisa dele (minimização, LGPD)
    fatos = (
        eventos.join(produtos.select("product_id", "category"), "product_id")
        .select("event_id", "product_id", "category", "event_type", "price", "ts",
                F.date_format(F.col("ts").cast("timestamp"), "yyyy-MM").alias("ano_mes"))
        .persist()
    )
    compra = F.col("event_type") == "purchase"
    receita = F.sum(F.when(compra, F.col("price"))).cast(DINHEIRO)

    def contar(tipo):
        return F.sum(F.when(F.col("event_type") == tipo, 1).otherwise(0))

    def gravar(dados, nome, *particoes):
        escritor = dados.write.mode("overwrite")
        if particoes:
            escritor = escritor.partitionBy(*particoes)
        escritor.parquet(f"{saida}/gold/{nome}")

    gravar(fatos.filter(compra).groupBy("category").agg(receita.alias("revenue")).coalesce(1),
           "receita_por_categoria")
    funil = fatos.groupBy("ano_mes", "category").agg(
        contar("view").alias("visualizacoes"),
        contar("add_to_cart").alias("carrinhos"),
        contar("purchase").alias("compras"),
        F.coalesce(receita, F.lit(0).cast(DINHEIRO)).alias("receita"),
    ).withColumn(
        "compras_por_100_views",
        F.when(F.col("visualizacoes") > 0, F.round(100 * F.col("compras") / F.col("visualizacoes"), 2)),
    )
    gravar(funil.coalesce(1), "funil_categoria_mes")
    # a mesma tabela em duas organizações físicas, para comparar no Athena
    gravar(fatos.repartition(4), "eventos_sem_particao")
    gravar(fatos.repartition("ano_mes"), "eventos_por_mes", "ano_mes")
    fatos.unpersist()


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="raiz do raw (disco ou s3://)")
    parser.add_argument("--output", required=True, help="raiz de silver, quarentena e gold")
    args, _ = parser.parse_known_args(argv)  # o Glue acrescenta argumentos próprios
    spark = SparkSession.builder.appName("mercadofacil-etl").getOrCreate()
    spark.conf.set("spark.sql.session.timeZone", "UTC")
    entrada, saida = args.input.rstrip("/"), args.output.rstrip("/")
    eventos, produtos = construir_silver(spark, entrada, saida)
    construir_gold(saida, eventos, produtos)


if __name__ == "__main__":
    main()

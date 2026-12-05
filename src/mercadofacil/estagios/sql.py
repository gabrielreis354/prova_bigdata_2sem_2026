"""Receita por categoria com DataFrames e agregação em SQL."""
from mercadofacil.saida import duas_casas, gravar_csv
from mercadofacil.spark import sessao

CONSULTA = """
SELECT p.category, SUM(CAST(e.price AS DECIMAL(18, 2))) AS revenue
FROM events e
JOIN products p ON p.product_id = e.product_id
WHERE e.event_type = 'purchase'
GROUP BY p.category
ORDER BY p.category
"""


def executar(entrada, saida):
    spark = sessao()
    for nome in ("events", "products"):
        spark.read.parquet(str(entrada / f"{nome}.parquet")).createOrReplaceTempView(nome)
    linhas = spark.sql(CONSULTA).collect()
    gravar_csv(saida, ["category", "revenue"], [(l.category, duas_casas(l.revenue)) for l in linhas])

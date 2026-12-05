"""Cinco categorias de maior receita, com função de janela."""
from mercadofacil.saida import duas_casas, gravar_csv, ler_csv
from mercadofacil.spark import sessao

CONSULTA = """
SELECT category, revenue, rank FROM (
    SELECT category, revenue,
           ROW_NUMBER() OVER (ORDER BY revenue DESC, category ASC) AS rank
    FROM receita
) WHERE rank <= 5
ORDER BY rank
"""


def executar(entrada, saida):
    cabecalho = ["category", "revenue"]
    ler_csv(entrada, cabecalho)  # falha cedo se a entrada não for a saída do sql
    spark = sessao()
    (
        spark.read.schema("category STRING, revenue DECIMAL(18, 2)")
        .option("header", True).option("mode", "FAILFAST")
        .option("escape", '"')
        .csv(str(entrada))
        .createOrReplaceTempView("receita")
    )
    linhas = spark.sql(CONSULTA).collect()
    gravar_csv(saida, [*cabecalho, "rank"],
               [(l.category, duas_casas(l.revenue), l.rank) for l in linhas])

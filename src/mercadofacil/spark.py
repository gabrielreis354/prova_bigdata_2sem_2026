"""Sessão Spark local única, configurada para rodar sem rede."""
import tempfile

from pyspark.sql import SparkSession

_sessao = None


def sessao() -> SparkSession:
    global _sessao
    if _sessao is None:
        _sessao = (
            SparkSession.builder.master("local[*]")
            .appName("mercadofacil")
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.driver.bindAddress", "127.0.0.1")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "4")
            .config("spark.sql.session.timeZone", "UTC")
            .config("spark.sql.warehouse.dir", tempfile.gettempdir() + "/spark-warehouse")
            .getOrCreate()
        )
        _sessao.sparkContext.setLogLevel("ERROR")
    return _sessao


def encerrar() -> None:
    global _sessao
    if _sessao is not None:
        _sessao.stop()
        _sessao = None

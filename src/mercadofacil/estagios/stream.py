"""Contagem por tipo de evento consumindo o arquivo como fluxo (Structured Streaming)."""
import math
import sys
import tempfile
from itertools import islice
from pathlib import Path

from mercadofacil.saida import gravar_csv
from mercadofacil.spark import sessao

MICRO_LOTES = 6


def publicar_em_partes(entrada: Path, destino: Path) -> None:
    """Simula o produtor: publica o log em partes que chegam à pasta observada."""
    with open(entrada, "rb") as arquivo:
        total = sum(1 for _ in arquivo)
    tamanho = max(1, math.ceil(total / MICRO_LOTES))
    with open(entrada, "rb") as arquivo:
        for indice in range(MICRO_LOTES):
            parte = list(islice(arquivo, tamanho))
            if not parte:
                break
            (destino / f"parte-{indice:03d}.jsonl").write_bytes(b"".join(parte))


def contar_em_fluxo(entrada: Path):
    """Devolve ({event_type: contagem}, número de micro-lotes processados)."""
    spark = sessao()
    with tempfile.TemporaryDirectory() as base:
        origem, checkpoint = Path(base, "origem"), Path(base, "checkpoint")
        origem.mkdir()
        publicar_em_partes(entrada, origem)
        eventos = (
            spark.readStream.schema("event_type STRING")
            .option("maxFilesPerTrigger", 1)
            .option("mode", "FAILFAST")
            .json(str(origem))
        )
        consulta = (
            eventos.groupBy("event_type").count()
            .writeStream.outputMode("complete")
            .format("memory").queryName("contagem_eventos")
            .option("checkpointLocation", str(checkpoint))
            .trigger(availableNow=True)
            .start()
        )
        consulta.awaitTermination()
        lotes = sum(1 for p in consulta.recentProgress if p["numInputRows"] > 0)
        linhas = spark.table("contagem_eventos").collect()
        spark.catalog.dropTempView("contagem_eventos")
    contagem = {l["event_type"]: l["count"] for l in linhas}
    if None in contagem:
        raise ValueError("há eventos sem event_type")
    return dict(sorted(contagem.items())), lotes


def executar(entrada, saida):
    contagem, lotes = contar_em_fluxo(entrada)
    print(f"micro-lotes processados: {lotes}", file=sys.stderr)
    gravar_csv(saida, ["event_type", "count"], contagem.items())

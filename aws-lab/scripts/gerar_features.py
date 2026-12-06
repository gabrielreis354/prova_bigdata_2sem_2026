"""Gera só o ``features.parquet`` usando menos memória.

Para máquinas em que ``gerar_dados.py`` é encerrado por falta de memória na
última etapa. Não altera o gerador: chama as funções dele e libera o que já não
é necessário, produzindo os mesmos bytes.

Uso (da raiz do repositório): python aws-lab/scripts/gerar_features.py <volume> <diretório>
"""
import gc
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import gerar_dados as g  # noqa: E402


def main(volume: int, saida: Path) -> None:
    dados = g.gerar_dataset(seed=42, volume=volume)
    dados.reviews.clear()
    gc.collect()
    features = g.derivar_features(dados)
    dados.events.clear()
    dados.products.clear()
    gc.collect()
    saida.mkdir(parents=True, exist_ok=True)
    g._escrever_parquet(features, saida / "features.parquet", g.FEATURES_COLS)


if __name__ == "__main__":
    main(int(sys.argv[1]), Path(sys.argv[2]))

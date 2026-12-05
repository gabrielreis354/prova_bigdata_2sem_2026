"""Gera os PNGs de docs/visualizacao.md a partir dos resultados dos estágios.

Uso: python scripts/graficos.py <diretório de resultados> [diretório das imagens]
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

AZUL, TINTA, SUAVE, SUPERFICIE = "#2a78d6", "#0b0b0b", "#52514e", "#fcfcfb"
ETAPAS = [("view", "Visualização"), ("add_to_cart", "Carrinho"), ("purchase", "Compra")]


def barras(rotulos, valores, anotacoes, titulo, eixo, destino):
    figura, ax = plt.subplots(figsize=(8, 0.7 * len(rotulos) + 1.8), facecolor=SUPERFICIE)
    ax.set_facecolor(SUPERFICIE)
    desenho = ax.barh(rotulos, valores, height=0.6, color=AZUL)
    ax.invert_yaxis()
    ax.bar_label(desenho, labels=anotacoes, padding=6, color=TINTA)
    ax.set_xlim(0, max(valores) * 1.3)
    ax.set_title(titulo, loc="left", color=TINTA, fontsize=13, pad=12)
    ax.set_xlabel(eixo, color=SUAVE)
    ax.tick_params(colors=SUAVE, length=0)
    ax.xaxis.grid(True, color="#e5e4e0", linewidth=0.8)
    ax.set_axisbelow(True)
    for lado in ax.spines.values():
        lado.set_visible(False)
    figura.tight_layout()
    figura.savefig(destino, dpi=160)
    plt.close(figura)


def main(resultados: Path, imagens: Path):
    imagens.mkdir(parents=True, exist_ok=True)
    with open(resultados / "dashboard_dataset.csv", encoding="utf-8", newline="") as arquivo:
        painel = list(csv.DictReader(arquivo))
    barras(
        [l["category"] for l in painel],
        [float(l["revenue"]) for l in painel],
        [f"{l['revenue']} ({l['pct_share']}%)" for l in painel],
        "Receita por categoria (participação no ranking)",
        "Receita (R$)",
        imagens / "receita_por_categoria.png",
    )
    contagem = json.loads((resultados / "pipeline_summary.json").read_text("utf-8"))["event_counts"]
    valores = [contagem.get(chave, 0) for chave, _ in ETAPAS]
    barras(
        [nome for _, nome in ETAPAS],
        valores,
        [f"{v} ({100 * v / valores[0]:.1f}% das visualizações)" if i else str(v)
         for i, v in enumerate(valores)],
        "Funil de eventos",
        "Quantidade de eventos",
        imagens / "funil_de_eventos.png",
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2] if len(sys.argv) > 2 else "docs/img"))

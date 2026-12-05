#!/usr/bin/env bash
# Gera o dataset em escala no container. Uso: gerar.sh [volume]
source "$(dirname "$0")/comum.sh"

garantir_imagem
carimbo "gerando o dataset em escala"
docker run --rm --network none -v "$RAIZ":/app -w /app "$IMAGEM" \
  python gerar_dados.py --modo escala --seed 42 --saida aws-lab/data/escala ${1:+--volume "$1"}
ls -l "$RAIZ/aws-lab/data/escala"

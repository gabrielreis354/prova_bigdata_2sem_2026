#!/usr/bin/env bash
# Roda o job no container, sem rede. Uso: job_local.sh [entrada] [saida]
# (caminhos relativos à raiz do repositório)
source "$(dirname "$0")/comum.sh"

entrada="${1:-aws-lab/data/escala}"
saida="${2:-aws-lab/data/saida_job}"
garantir_imagem
carimbo "job local: $entrada -> $saida"
docker run --rm --network none -v "$RAIZ":/app -w /app "$IMAGEM" \
  spark-submit aws-lab/job/job.py --input "$entrada" --output "$saida"
carimbo "job local concluído"

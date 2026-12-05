#!/usr/bin/env bash
# Interface de Execução: ./run.sh <estagio> --input <caminho> [--output <arquivo>] [--port <porta>]
set -euo pipefail
raiz="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
export PYTHONPATH="$raiz/src${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONHASHSEED=0
export PYTHONDONTWRITEBYTECODE=1
export SPARK_LOCAL_IP=127.0.0.1
exec python -m mercadofacil "$@"

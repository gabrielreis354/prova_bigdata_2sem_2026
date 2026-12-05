#!/usr/bin/env bash
# Funções compartilhadas. Códigos de saída:
#   1 = falha do passo   2 = não foi possível falar com a AWS   3 = trava de segurança
set -euo pipefail

REGIAO=us-east-1
INTERVALO="${INTERVALO:-30}"       # segundos entre consultas de estado
TENTATIVAS="${TENTATIVAS:-10}"     # consultas seguidas sem resposta antes de desistir
RAIZ="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../.." && pwd)"
INFRA="$RAIZ/aws-lab/infra"
IMAGEM="${IMAGEM:-mercadofacil}"

carimbo() { echo "== $(date '+%Y-%m-%d %H:%M:%S %Z') | $*"; }

abortar() { echo "ABORTADO: $*" >&2; exit 3; }
sem_conexao() { echo "FALHA DE CONEXAO (não é erro do código): $*" >&2; exit 2; }

# Só deixa seguir com a sessão do Learner Lab em us-east-1.
exigir_learner_lab() {
  local regiao arn
  regiao="${AWS_REGION:-${AWS_DEFAULT_REGION:-$(aws configure get region || true)}}"
  [ "$regiao" = "$REGIAO" ] || abortar "região '${regiao:-indefinida}'; use $REGIAO."
  arn="$(aws sts get-caller-identity --query Arn --output text)" \
    || sem_conexao "sts get-caller-identity não respondeu (rede ou credenciais expiradas; veja a mensagem acima)."
  case "$arn" in
    *:root) abortar "identidade root. Nunca use o root." ;;
    arn:aws:sts::*:assumed-role/voclabs/*|arn:aws:sts::*:assumed-role/LabRole/*) ;;
    *) abortar "a identidade não é a sessão do Learner Lab (voclabs ou LabRole)." ;;
  esac
  export AWS_REGION="$REGIAO" AWS_DEFAULT_REGION="$REGIAO"
}

saida_terraform() {
  terraform -chdir="$INFRA" output -raw "$1" \
    || abortar "output '$1' indisponível: rode aplicar.sh antes."
}

# consultar_com_retry <comando...>: repete enquanto a AWS não responder.
consultar_com_retry() {
  local i
  for ((i = 1; i <= TENTATIVAS; i++)); do
    "$@" && return 0
    echo "sem resposta da AWS (tentativa $i/$TENTATIVAS)" >&2
    sleep "$INTERVALO"
  done
  return 1
}

garantir_imagem() {
  docker image inspect "$IMAGEM" > /dev/null 2>&1 || docker build -t "$IMAGEM" "$RAIZ"
}

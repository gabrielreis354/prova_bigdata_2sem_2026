#!/usr/bin/env bash
# Inicia o job Glue e espera terminar.
# Uso: rodar_job.sh              inicia uma execução
#      rodar_job.sh <run-id>     só acompanha uma execução já iniciada
source "$(dirname "$0")/comum.sh"

exigir_learner_lab
job="$(saida_terraform job)"
execucao="${1:-}"
if [ -z "$execucao" ]; then
  execucao="$(aws glue start-job-run --job-name "$job" --query JobRunId --output text)" \
    || sem_conexao "start-job-run sem resposta. Confira no console antes de repetir."
fi
carimbo "job $job, execução $execucao (para retomar: rodar_job.sh $execucao)"

while true; do
  resposta="$(consultar_com_retry aws glue get-job-run --job-name "$job" --run-id "$execucao" \
    --query 'JobRun.[JobRunState,ExecutionTime,ErrorMessage]' --output text)" \
    || sem_conexao "o job pode continuar rodando. Retome: rodar_job.sh $execucao"
  IFS=$'\t' read -r estado segundos erro <<< "$resposta"
  carimbo "estado=$estado tempo=${segundos}s"
  case "$estado" in
    SUCCEEDED) exit 0 ;;
    FAILED|STOPPED|TIMEOUT|ERROR|EXPIRED) echo "FALHA NO JOB ($estado): $erro" >&2; exit 1 ;;
  esac
  sleep "$INTERVALO"
done

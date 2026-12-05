#!/usr/bin/env bash
# Executa as consultas no Athena e mostra resultado, bytes lidos e tempo.
# Uso: consultar.sh [arquivo.sql ...]   (padrão: todas em consultas/)
source "$(dirname "$0")/comum.sh"

exigir_learner_lab
banco="$(saida_terraform banco)"
destino="s3://$(saida_terraform bucket)/athena-results/"
[ "$#" -gt 0 ] || set -- "$RAIZ"/aws-lab/scripts/consultas/*.sql

for arquivo in "$@"; do
  id="$(aws athena start-query-execution --query-string "file://$(readlink -f "$arquivo")" \
    --query-execution-context "Database=$banco" \
    --result-configuration "OutputLocation=$destino" \
    --query QueryExecutionId --output text)" || sem_conexao "consulta não iniciada: $arquivo"
  while true; do
    estado="$(consultar_com_retry aws athena get-query-execution --query-execution-id "$id" \
      --query QueryExecution.Status.State --output text)" || sem_conexao "estado da consulta $id."
    case "$estado" in
      SUCCEEDED) break ;;
      FAILED|CANCELLED)
        echo "FALHA NA CONSULTA $arquivo:" >&2
        aws athena get-query-execution --query-execution-id "$id" \
          --query QueryExecution.Status.StateChangeReason --output text >&2
        exit 1 ;;
    esac
    sleep 3
  done
  carimbo "$(basename "$arquivo")"
  cat "$arquivo"
  aws athena get-query-results --query-execution-id "$id" --no-paginate --max-results 40 \
    --query "ResultSet.Rows[].join(' | ', Data[].VarCharValue)" --output text \
    | tr '\t' '\n' || sem_conexao "resultado da consulta $id."
  aws athena get-query-execution --query-execution-id "$id" \
    --query 'QueryExecution.Statistics.{bytes_lidos:DataScannedInBytes,tempo_ms:TotalExecutionTimeInMillis}' \
    --output table
done

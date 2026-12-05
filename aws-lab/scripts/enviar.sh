#!/usr/bin/env bash
# Envia o dataset, sem alteração, para raw/. Pode ser repetido após queda de rede.
# Uso: enviar.sh [diretório]
source "$(dirname "$0")/comum.sh"

dados="${1:-$RAIZ/aws-lab/data/escala}"
[ -f "$dados/events.jsonl" ] || abortar "events.jsonl não encontrado em $dados: rode gerar.sh."
exigir_learner_lab
destino="s3://$(saida_terraform bucket)/raw/"
carimbo "enviando $dados -> $destino"
consultar_com_retry aws s3 sync "$dados" "$destino" || sem_conexao "envio incompleto; rode de novo."
carimbo "conteúdo de raw/"
aws s3 ls "$destino" --recursive --summarize --human-readable

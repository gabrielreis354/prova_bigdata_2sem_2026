#!/usr/bin/env bash
# Roda o crawler sobre a gold e lista as tabelas. Se já estiver rodando, só acompanha.
source "$(dirname "$0")/comum.sh"

exigir_learner_lab
crawler="$(saida_terraform crawler)"
banco="$(saida_terraform banco)"
estado_atual() {
  aws glue get-crawler --name "$crawler" --query 'Crawler.[State,LastCrawl.Status]' --output text
}

resposta="$(consultar_com_retry estado_atual)" || sem_conexao "estado do crawler indisponível."
if [[ "$resposta" == READY* ]]; then
  aws glue start-crawler --name "$crawler" || sem_conexao "start-crawler falhou; veja a mensagem acima."
fi

while true; do
  sleep "$INTERVALO"
  resposta="$(consultar_com_retry estado_atual)" || sem_conexao "o crawler pode continuar; rode de novo."
  read -r estado ultimo <<< "$resposta"
  carimbo "crawler=$estado último=$ultimo"
  [ "$estado" = READY ] && break
done
[ "$ultimo" = SUCCEEDED ] || { echo "FALHA NO CRAWLER: $ultimo" >&2; exit 1; }
aws glue get-tables --database-name "$banco" --query 'TableList[].Name' --output table

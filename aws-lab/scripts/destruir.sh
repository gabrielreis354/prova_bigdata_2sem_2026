#!/usr/bin/env bash
# Remove tudo o que o Terraform criou (o bucket é esvaziado antes).
# Rode ao FIM DE CADA SESSÃO. Se a rede cair no meio, rode de novo.
source "$(dirname "$0")/comum.sh"

exigir_learner_lab
carimbo "terraform destroy"
terraform -chdir="$INFRA" destroy || { echo "FALHA NO DESTROY: há recursos ativos. Rode de novo." >&2; exit 1; }
restantes="$(terraform -chdir="$INFRA" state list)"
[ -z "$restantes" ] || { echo "AINDA NO ESTADO:" >&2; echo "$restantes" >&2; exit 1; }
carimbo "destroy concluído"

#!/usr/bin/env bash
# Cria a infraestrutura. O Terraform pede confirmação antes do apply.
source "$(dirname "$0")/comum.sh"

exigir_learner_lab
[ -f "$INFRA/terraform.tfvars" ] || abortar "crie $INFRA/terraform.tfvars a partir do .example."
terraform -chdir="$INFRA" init -input=false
carimbo "terraform plan"
terraform -chdir="$INFRA" plan -input=false
carimbo "terraform apply"
terraform -chdir="$INFRA" apply
carimbo "apply concluído. Ao terminar a sessão, rode destruir.sh"

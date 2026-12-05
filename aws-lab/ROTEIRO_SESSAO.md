# Roteiro da sessão no Learner Lab

Para aproveitar as cerca de 4 horas. Comandos da raiz do repositório, no mesmo
terminal.

## Antes de iniciar o Lab

- [ ] `docker version`, `terraform version` e `aws --version` respondem.
- [ ] `aws-lab/data/pequeno/` (200 mil eventos) e `aws-lab/data/escala/`
      (5 milhões) já gerados.
- [ ] Internet estável.

## Credenciais

Iniciar o Lab, abrir **AWS Details → Show** e criar `aws-creds.sh` na raiz do
projeto, com fim de linha LF:

```bash
export AWS_ACCESS_KEY_ID="..."
export AWS_SECRET_ACCESS_KEY="..."
export AWS_SESSION_TOKEN="..."
export AWS_REGION=us-east-1
export AWS_DEFAULT_REGION=us-east-1
export AWS_PAGER=""
# ignora as outras contas configuradas na máquina
export AWS_SHARED_CREDENTIALS_FILE=/dev/null
export AWS_CONFIG_FILE=/dev/null
unset AWS_PROFILE
```

```bash
source ./aws-creds.sh
```

O arquivo é ignorado pelo git e pelo Docker. Não cole as chaves em conversas nem
nos prints.

`aplicar.sh` e `destruir.sh` pedem que se digite `yes`: rode-os em um terminal
interativo.

## Sequência

| # | Comando | Print | Conferir |
|---|---|---|---|
| 1 | `date; aws sts get-caller-identity` | **evidência 1** | o ARN contém `voclabs` ou `LabRole` |
| 2 | preencher `aws-lab/infra/terraform.tfvars` | | ARN da `LabRole` e nome único do bucket |
| 3 | `aws-lab/scripts/aplicar.sh` | **evidência 2** | o `plan` termina sem erro; `Apply complete` |
| 4 | `aws-lab/scripts/enviar.sh aws-lab/data/pequeno` | | envio completo |
| 5 | `aws-lab/scripts/rodar_job.sh` | | `SUCCEEDED`; anotar o tempo |
| 6 | `aws-lab/scripts/rodar_crawler.sh` | | 4 tabelas |
| 7 | `aws-lab/scripts/consultar.sh` | | as 4 consultas com resultado |
| 8 | `aws-lab/scripts/enviar.sh aws-lab/data/escala` | **evidência 3** | total de objetos e tamanho |
| 9 | `aws-lab/scripts/rodar_job.sh` | **evidência 4** | `SUCCEEDED`; print também do console do Glue |
| 10 | `aws-lab/scripts/rodar_crawler.sh` | | |
| 11 | `aws-lab/scripts/consultar.sh` | **evidência 5** | anotar bytes lidos e tempo das consultas 03 e 04; print do console em `us-east-1` |
| 12 | logs do job no CloudWatch (linhas `raw= silver= quarentena=`) | | anotar |
| 13 | `aws-lab/scripts/destruir.sh` | **evidência 6** | `destroy concluído` |
| 14 | apagar os grupos de log `/aws-glue` (veja `nuvem.md`) | | |

Todos os prints com **data e hora visíveis** e com número da conta, chaves e
tokens mascarados. Salvar em `aws-lab/evidencias/`.

## Se algo falhar

| Situação | O que fazer |
|---|---|
| Saída `2` (conexão ou credencial) | restabelecer, refazer o `source` se a sessão renovou, repetir o passo |
| Rede caiu com o job rodando | `rodar_job.sh <run-id>` (o id aparece no início) |
| `aplicar.sh` falha no bucket ou no `aws_s3_object` | guardar a mensagem completa antes de mudar o Terraform |
| Faltam cerca de 30 minutos de sessão | parar e rodar `destruir.sh` |
| `destruir.sh` falha | repetir até concluir; conferir bucket, job e crawler no console |

**A sessão nunca termina sem o `destroy`.**

locals {
  bucket = terraform_data.esvaziar_bucket.input
  # tabelas gravadas pelo job: um alvo do crawler para cada uma
  tabelas_gold = [
    "receita_por_categoria",
    "funil_categoria_mes",
    "eventos_sem_particao",
    "eventos_por_mes",
  ]
}

resource "aws_glue_catalog_database" "mercadofacil" {
  name = "mercadofacil"
}

resource "aws_s3_object" "job" {
  bucket      = local.bucket
  key         = "scripts/job.py"
  source      = "${path.module}/../job/job.py"
  source_hash = filemd5("${path.module}/../job/job.py")

  # garante que o bucket só é esvaziado depois que o Terraform remover o objeto
  depends_on = [terraform_data.esvaziar_bucket]
}

resource "aws_glue_job" "etl" {
  name              = "mercadofacil-etl"
  role_arn          = var.lab_role_arn
  glue_version      = "4.0"
  worker_type       = "G.1X"
  number_of_workers = var.workers
  max_retries       = 0  # uma falha não consome crédito repetindo sozinha
  timeout           = 30 # minutos

  command {
    name            = "glueetl"
    python_version  = "3"
    script_location = "s3://${local.bucket}/${aws_s3_object.job.key}"
  }

  default_arguments = {
    "--input"  = "s3://${local.bucket}/raw"
    "--output" = "s3://${local.bucket}"
  }
}

resource "aws_glue_crawler" "gold" {
  name          = "mercadofacil-gold"
  role          = var.lab_role_arn
  database_name = aws_glue_catalog_database.mercadofacil.name

  dynamic "s3_target" {
    for_each = local.tabelas_gold
    content {
      path = "s3://${local.bucket}/gold/${s3_target.value}/"
    }
  }
}

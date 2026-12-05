output "bucket" {
  description = "Bucket das camadas raw, silver, quarentena e gold."
  value       = local.bucket
}

output "job" {
  description = "Nome do job Glue."
  value       = aws_glue_job.etl.name
}

output "crawler" {
  description = "Nome do crawler da gold."
  value       = aws_glue_crawler.gold.name
}

output "banco" {
  description = "Banco do catálogo consultado no Athena."
  value       = aws_glue_catalog_database.mercadofacil.name
}

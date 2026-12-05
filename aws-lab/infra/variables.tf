variable "lab_role_arn" {
  description = "ARN da LabRole do Learner Lab (AWS Details ou console do IAM)."
  type        = string

  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:role/LabRole$", var.lab_role_arn))
    error_message = "Informe o ARN completo da LabRole: arn:aws:iam::<conta>:role/LabRole."
  }
}

variable "bucket_name" {
  description = "Nome do bucket S3, único em toda a AWS."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.bucket_name))
    error_message = "Use de 3 a 63 caracteres: letras minúsculas, números e hífen."
  }
}

variable "workers" {
  description = "Número de workers G.1X do job Glue."
  type        = number
  default     = 2

  validation {
    condition     = var.workers >= 2 && var.workers <= 4
    error_message = "Use de 2 (mínimo do Glue) a 4 workers, para poupar o crédito do Lab."
  }
}

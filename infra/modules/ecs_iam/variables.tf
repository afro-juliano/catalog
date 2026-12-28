variable "name_prefix" {
  type        = string
  description = "Prefixo dos nomes das roles e políticas IAM do laboratório."

  validation {
    condition = (
      length(var.name_prefix) >= 3
      && length(var.name_prefix) <= 40
      && can(regex("^[a-z0-9][a-z0-9-]*[a-z0-9]$", var.name_prefix))
    )
    error_message = "O prefixo deve ter de 3 a 40 caracteres minúsculos, números ou hífens."
  }
}

variable "ecr_repository_arn" {
  type        = string
  description = "ARN do repositório ECR da aplicação."

  validation {
    condition     = startswith(var.ecr_repository_arn, "arn:aws:ecr:")
    error_message = "ecr_repository_arn deve ser um ARN ECR válido."
  }
}

variable "log_group_arn" {
  type        = string
  description = "ARN do grupo de CloudWatch Logs da aplicação."

  validation {
    condition     = startswith(var.log_group_arn, "arn:aws:logs:")
    error_message = "log_group_arn deve ser um ARN CloudWatch Logs válido."
  }
}

variable "image_bucket_arn" {
  type        = string
  description = "ARN do bucket S3 privado de imagens."

  validation {
    condition     = startswith(var.image_bucket_arn, "arn:aws:s3:::")
    error_message = "image_bucket_arn deve ser um ARN S3 válido."
  }
}

variable "tags" {
  type        = map(string)
  description = "Tags obrigatórias das roles e políticas IAM."

  validation {
    condition = (
      length(setsubtract(toset(["Project", "Environment", "Owner", "ManagedBy"]), toset(keys(var.tags)))) == 0
      && alltrue([for value in var.tags : trimspace(value) != ""])
    )
    error_message = "As tags Project, Environment, Owner e ManagedBy são obrigatórias e não podem estar vazias."
  }
}

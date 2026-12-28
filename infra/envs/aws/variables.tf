variable "region" {
  type        = string
  description = "Região do laboratório AWS."
  default     = "us-east-1"
}

variable "availability_zone" {
  type        = string
  description = "Zona de disponibilidade da subnet pública única."
  default     = "us-east-1a"

  validation {
    condition     = trimspace(var.availability_zone) != ""
    error_message = "availability_zone não pode estar vazia."
  }
}

variable "name_prefix" {
  type        = string
  description = "Prefixo dos nomes dos recursos do laboratório."
  default     = "catalog-lab"

  validation {
    condition = (
      length(var.name_prefix) >= 3
      && length(var.name_prefix) <= 40
      && can(regex("^[a-z0-9][a-z0-9-]*[a-z0-9]$", var.name_prefix))
    )
    error_message = "O prefixo deve ter de 3 a 40 caracteres minúsculos, números ou hífens."
  }
}

variable "owner" {
  type        = string
  description = "Responsável pelo laboratório descartável."
  default     = "catalog-lab"

  validation {
    condition     = trimspace(var.owner) != ""
    error_message = "O responsável não pode estar vazio."
  }
}

variable "operator_cidr" {
  type        = string
  description = "CIDR IPv4 do operador autorizado a acessar o endpoint HTTP temporário do laboratório."

  validation {
    condition = (
      can(cidrhost(var.operator_cidr, 0))
      && var.operator_cidr != "0.0.0.0/0"
      && tonumber(split("/", var.operator_cidr)[1]) > 0
    )
    error_message = "operator_cidr deve ser um CIDR IPv4 válido e restrito (0.0.0.0/0 é proibido)."
  }
}

variable "app_image_tag" {
  type        = string
  description = "Tag imutável (SHA do commit) da imagem da aplicação no ECR."

  validation {
    condition     = trimspace(var.app_image_tag) != "" && var.app_image_tag != "latest"
    error_message = "app_image_tag deve ser informada e não pode ser latest."
  }
}

variable "postgres_password" {
  type        = string
  description = "Senha descartável do sidecar PostgreSQL gerada para a execução do laboratório."
  sensitive   = true

  validation {
    condition     = length(trimspace(var.postgres_password)) >= 8
    error_message = "postgres_password deve ter ao menos 8 caracteres."
  }
}

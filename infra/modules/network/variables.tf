variable "name_prefix" {
  type        = string
  description = "Prefixo dos nomes dos recursos de rede do laboratório."

  validation {
    condition = (
      length(var.name_prefix) >= 3
      && length(var.name_prefix) <= 40
      && can(regex("^[a-z0-9][a-z0-9-]*[a-z0-9]$", var.name_prefix))
    )
    error_message = "O prefixo deve ter de 3 a 40 caracteres minúsculos, números ou hífens."
  }
}

variable "vpc_cidr" {
  type        = string
  description = "Bloco CIDR IPv4 da VPC do laboratório."
  default     = "10.42.0.0/16"

  validation {
    condition     = can(cidrhost(var.vpc_cidr, 2))
    error_message = "O bloco CIDR da VPC deve ser válido."
  }
}

variable "public_subnet_cidr" {
  type        = string
  description = "Bloco CIDR IPv4 da subnet pública única."
  default     = "10.42.1.0/24"

  validation {
    condition     = can(cidrhost(var.public_subnet_cidr, 1))
    error_message = "O bloco CIDR da subnet pública deve ser válido."
  }
}

variable "availability_zone" {
  type        = string
  description = "Zona de disponibilidade da subnet pública."
  default     = "us-east-1a"

  validation {
    condition     = trimspace(var.availability_zone) != ""
    error_message = "A zona de disponibilidade não pode estar vazia."
  }
}

variable "operator_cidr" {
  type        = string
  description = "CIDR IPv4 autorizado a acessar a porta HTTP do laboratório (nunca 0.0.0.0/0)."

  validation {
    condition = (
      can(cidrhost(var.operator_cidr, 0))
      && var.operator_cidr != "0.0.0.0/0"
      && tonumber(split("/", var.operator_cidr)[1]) > 0
    )
    error_message = "operator_cidr deve ser um CIDR IPv4 válido e restrito (0.0.0.0/0 é proibido)."
  }
}

variable "app_port" {
  type        = number
  description = "Porta TCP exposta pela aplicação."
  default     = 8000

  validation {
    condition     = var.app_port >= 1024 && var.app_port <= 65535
    error_message = "app_port deve estar entre 1024 e 65535."
  }
}

variable "tags" {
  type        = map(string)
  description = "Tags obrigatórias dos recursos de rede."

  validation {
    condition = (
      length(setsubtract(toset(["Project", "Environment", "Owner", "ManagedBy"]), toset(keys(var.tags)))) == 0
      && alltrue([for value in var.tags : trimspace(value) != ""])
    )
    error_message = "As tags Project, Environment, Owner e ManagedBy são obrigatórias e não podem estar vazias."
  }
}

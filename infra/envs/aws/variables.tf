variable "region" {
  type        = string
  description = "Região do laboratório AWS."
  default     = "us-east-1"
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

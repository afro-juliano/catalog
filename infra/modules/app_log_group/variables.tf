variable "log_group_name" {
  type        = string
  description = "Nome do grupo de logs da aplicação."

  validation {
    condition     = length(var.log_group_name) >= 1 && length(var.log_group_name) <= 512
    error_message = "O nome do grupo de logs deve ter entre 1 e 512 caracteres."
  }
}

variable "retention_in_days" {
  type        = number
  description = "Retenção mínima de logs do laboratório."
  default     = 1

  validation {
    condition     = var.retention_in_days == 1
    error_message = "A infraestrutura inicial usa retenção de um dia."
  }
}

variable "tags" {
  type        = map(string)
  description = "Tags obrigatórias do grupo de logs."

  validation {
    condition = (
      length(setsubtract(toset(["Project", "Environment", "Owner", "ManagedBy"]), toset(keys(var.tags)))) == 0
      && alltrue([for value in var.tags : trimspace(value) != ""])
    )
    error_message = "As tags Project, Environment, Owner e ManagedBy são obrigatórias e não podem estar vazias."
  }
}

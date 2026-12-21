variable "repository_name" {
  type        = string
  description = "Nome do repositório ECR da aplicação."

  validation {
    condition     = length(var.repository_name) >= 2 && length(var.repository_name) <= 256
    error_message = "O nome do repositório deve ter entre 2 e 256 caracteres."
  }
}

variable "tags" {
  type        = map(string)
  description = "Tags obrigatórias do repositório."

  validation {
    condition = (
      length(setsubtract(toset(["Project", "Environment", "Owner", "ManagedBy"]), toset(keys(var.tags)))) == 0
      && alltrue([for value in var.tags : trimspace(value) != ""])
    )
    error_message = "As tags Project, Environment, Owner e ManagedBy são obrigatórias e não podem estar vazias."
  }
}

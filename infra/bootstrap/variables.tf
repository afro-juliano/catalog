variable "region" {
  type        = string
  description = "Região AWS da fundação de bootstrap."
  default     = "us-east-1"
}

variable "name_prefix" {
  type        = string
  description = "Prefixo dos recursos da fundação de bootstrap."
  default     = "catalog-bootstrap"

  validation {
    condition = (
      length(var.name_prefix) >= 3
      && length(var.name_prefix) <= 32
      && can(regex("^[a-z0-9][a-z0-9-]*[a-z0-9]$", var.name_prefix))
    )
    error_message = "O prefixo de bootstrap deve ter de 3 a 32 caracteres minúsculos, números ou hífens."
  }
}

variable "lab_name_prefix" {
  type        = string
  description = "Prefixo dos recursos do ambiente de laboratório gerenciado pela role OIDC."
  default     = "catalog-lab"

  validation {
    condition = (
      length(var.lab_name_prefix) >= 3
      && length(var.lab_name_prefix) <= 40
      && can(regex("^[a-z0-9][a-z0-9-]*[a-z0-9]$", var.lab_name_prefix))
    )
    error_message = "O prefixo do laboratório deve ter de 3 a 40 caracteres minúsculos, números ou hífens."
  }
}

variable "owner" {
  type        = string
  description = "Responsável pela fundação descartável."
  default     = "catalog-lab"

  validation {
    condition     = trimspace(var.owner) != ""
    error_message = "O responsável não pode estar vazio."
  }
}

variable "github_repository" {
  type        = string
  description = "Repositório GitHub autorizado no formato owner/repo."
  default     = "afro-juliano/catalog"

  validation {
    condition     = can(regex("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", var.github_repository))
    error_message = "github_repository deve estar no formato owner/repo."
  }
}

variable "github_allowed_subjects" {
  type        = list(string)
  description = "Subjects OIDC do GitHub autorizados a assumir a role do laboratório."
  default     = ["repo:afro-juliano/catalog:environment:aws-lab"]

  validation {
    condition = (
      length(var.github_allowed_subjects) > 0
      && alltrue([
        for subject in var.github_allowed_subjects :
        subject != "*"
        && subject != "repo:*"
        && can(regex("^repo:[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+:(environment|ref):", subject))
      ])
    )
    error_message = "github_allowed_subjects deve conter apenas subjects explícitos no formato repo:owner/repo:(environment|ref):..."
  }
}

variable "github_oidc_thumbprints" {
  type        = list(string)
  description = "Thumbprints SHA-1 do provedor OIDC do GitHub Actions."
  default = [
    "6938fd4d98bab03faadb97b34396831e3780aea1",
    "1c58a3a8518e8759bf075b76b750d4f2df264fcd"
  ]

  validation {
    condition = (
      length(var.github_oidc_thumbprints) > 0
      && alltrue([for item in var.github_oidc_thumbprints : can(regex("^[0-9a-f]{40}$", item))])
    )
    error_message = "github_oidc_thumbprints deve conter ao menos um thumbprint SHA-1 hexadecimal válido."
  }
}

variable "budget_limit_usd" {
  type        = string
  description = "Limite mensal de alerta no AWS Budgets em USD (não bloqueia gastos)."
  default     = "1"

  validation {
    condition     = can(tonumber(var.budget_limit_usd)) && tonumber(var.budget_limit_usd) > 0
    error_message = "budget_limit_usd deve ser um valor numérico positivo."
  }
}

variable "budget_alert_emails" {
  type        = list(string)
  description = "Lista opcional de e-mails para receber alertas do AWS Budgets."
  default     = []

  validation {
    condition     = alltrue([for email in var.budget_alert_emails : can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", email))])
    error_message = "Todos os itens de budget_alert_emails devem ser endereços de e-mail válidos."
  }
}

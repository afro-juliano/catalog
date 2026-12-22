variable "cluster_name" {
  type        = string
  description = "Nome do cluster ECS do laboratório."

  validation {
    condition     = trimspace(var.cluster_name) != ""
    error_message = "cluster_name não pode estar vazio."
  }
}

variable "task_family" {
  type        = string
  description = "Família da task definition Fargate."

  validation {
    condition     = trimspace(var.task_family) != ""
    error_message = "task_family não pode estar vazia."
  }
}

variable "service_name" {
  type        = string
  description = "Nome do serviço ECS do laboratório."

  validation {
    condition     = trimspace(var.service_name) != ""
    error_message = "service_name não pode estar vazio."
  }
}

variable "aws_region" {
  type        = string
  description = "Região AWS configurada no driver awslogs."
  default     = "us-east-1"

  validation {
    condition     = trimspace(var.aws_region) != ""
    error_message = "aws_region não pode estar vazia."
  }
}

variable "task_cpu" {
  type        = string
  description = "CPU da tarefa Fargate."
  default     = "512"

  validation {
    condition     = contains(["256", "512", "1024"], var.task_cpu)
    error_message = "task_cpu deve ser 256, 512 ou 1024 no perfil de laboratório."
  }
}

variable "task_memory" {
  type        = string
  description = "Memória da tarefa Fargate em MiB."
  default     = "1024"

  validation {
    condition     = contains(["512", "1024", "2048"], var.task_memory)
    error_message = "task_memory deve ser 512, 1024 ou 2048 no perfil de laboratório."
  }
}

variable "desired_count" {
  type        = number
  description = "Quantidade desejada de tarefas no laboratório (0 ou 1)."
  default     = 1

  validation {
    condition     = var.desired_count == 0 || var.desired_count == 1
    error_message = "desired_count deve ser 0 ou 1 no laboratório descartável."
  }
}

variable "execution_role_arn" {
  type        = string
  description = "ARN da execution role da tarefa ECS."

  validation {
    condition     = startswith(var.execution_role_arn, "arn:aws:iam::")
    error_message = "execution_role_arn deve ser um ARN IAM válido."
  }
}

variable "task_role_arn" {
  type        = string
  description = "ARN da task role da tarefa ECS."

  validation {
    condition     = startswith(var.task_role_arn, "arn:aws:iam::")
    error_message = "task_role_arn deve ser um ARN IAM válido."
  }
}

variable "public_subnet_id" {
  type        = string
  description = "Subnet pública única para a tarefa Fargate."

  validation {
    condition     = startswith(var.public_subnet_id, "subnet-")
    error_message = "public_subnet_id deve ser um identificador de subnet válido."
  }
}

variable "security_group_id" {
  type        = string
  description = "Security group restrito da aplicação."

  validation {
    condition     = startswith(var.security_group_id, "sg-")
    error_message = "security_group_id deve ser um identificador de security group válido."
  }
}

variable "log_group_name" {
  type        = string
  description = "Nome do grupo de CloudWatch Logs."

  validation {
    condition     = trimspace(var.log_group_name) != ""
    error_message = "log_group_name não pode estar vazio."
  }
}

variable "app_image" {
  type        = string
  description = "Referência da imagem da aplicação no ECR."

  validation {
    condition     = trimspace(var.app_image) != ""
    error_message = "app_image não pode estar vazia."
  }
}

variable "postgres_image" {
  type        = string
  description = "Imagem fixada do sidecar PostgreSQL."
  default     = "docker.io/library/postgres:17.12-bookworm@sha256:d37cf83f425854e3332fe14def56d7f1562ee512fe7b7888b9754e3b62d32a85"

  validation {
    condition     = strcontains(var.postgres_image, "@sha256:")
    error_message = "postgres_image deve usar digest fixado (@sha256:)."
  }
}

variable "app_port" {
  type        = number
  description = "Porta HTTP da aplicação."
  default     = 8000

  validation {
    condition     = var.app_port >= 1024 && var.app_port <= 65535
    error_message = "app_port deve estar entre 1024 e 65535."
  }
}

variable "app_env" {
  type        = string
  description = "Nome do ambiente passado à aplicação."
  default     = "lab"
}

variable "log_level" {
  type        = string
  description = "Nível de log da aplicação."
  default     = "INFO"
}

variable "postgres_db" {
  type        = string
  description = "Nome do banco PostgreSQL descartável."
  default     = "catalog"
}

variable "postgres_user" {
  type        = string
  description = "Usuário do banco PostgreSQL descartável."
  default     = "catalog"
}

variable "postgres_password" {
  type        = string
  description = "Senha descartável do banco PostgreSQL do laboratório."
  sensitive   = true

  validation {
    condition     = length(trimspace(var.postgres_password)) >= 8
    error_message = "postgres_password deve ter ao menos 8 caracteres."
  }
}

variable "tags" {
  type        = map(string)
  description = "Tags obrigatórias dos recursos ECS."

  validation {
    condition = (
      length(setsubtract(toset(["Project", "Environment", "Owner", "ManagedBy"]), toset(keys(var.tags)))) == 0
      && alltrue([for value in var.tags : trimspace(value) != ""])
    )
    error_message = "As tags Project, Environment, Owner e ManagedBy são obrigatórias e não podem estar vazias."
  }
}

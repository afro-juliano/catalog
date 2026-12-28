output "image_bucket_name" {
  description = "Nome do bucket de imagens do laboratório."
  value       = module.image_bucket.bucket_name
}

output "image_bucket_arn" {
  description = "ARN do bucket de imagens do laboratório."
  value       = module.image_bucket.bucket_arn
}

output "app_repository_name" {
  description = "Nome do repositório da aplicação no laboratório."
  value       = module.app_repository.repository_name
}

output "app_repository_url" {
  description = "URL do repositório da aplicação no laboratório."
  value       = module.app_repository.repository_url
}

output "app_log_group_name" {
  description = "Nome do grupo de logs do laboratório."
  value       = module.app_log_group.log_group_name
}

output "vpc_id" {
  description = "Identificador da VPC do laboratório."
  value       = module.network.vpc_id
}

output "public_subnet_id" {
  description = "Identificador da subnet pública do laboratório."
  value       = module.network.public_subnet_id
}

output "security_group_id" {
  description = "Identificador do security group restrito da aplicação."
  value       = module.network.security_group_id
}

output "ecs_execution_role_arn" {
  description = "ARN da execution role da tarefa ECS."
  value       = module.ecs_iam.execution_role_arn
}

output "ecs_task_role_arn" {
  description = "ARN da task role da tarefa ECS."
  value       = module.ecs_iam.task_role_arn
}

output "ecs_cluster_name" {
  description = "Nome do cluster ECS do laboratório."
  value       = module.ecs_service.cluster_name
}

output "ecs_service_name" {
  description = "Nome do serviço ECS do laboratório."
  value       = module.ecs_service.service_name
}

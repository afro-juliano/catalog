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

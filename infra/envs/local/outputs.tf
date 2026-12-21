output "image_bucket_name" {
  description = "Nome do bucket local de imagens."
  value       = module.image_bucket.bucket_name
}

output "image_bucket_arn" {
  description = "ARN do bucket local de imagens."
  value       = module.image_bucket.bucket_arn
}

output "app_repository_name" {
  description = "Nome do repositório local da aplicação."
  value       = module.app_repository.repository_name
}

output "app_repository_url" {
  description = "URL do repositório local da aplicação."
  value       = module.app_repository.repository_url
}

output "app_log_group_name" {
  description = "Nome do grupo local de logs."
  value       = module.app_log_group.log_group_name
}

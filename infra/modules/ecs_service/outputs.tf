output "cluster_name" {
  description = "Nome do cluster ECS."
  value       = aws_ecs_cluster.this.name
}

output "cluster_arn" {
  description = "ARN do cluster ECS."
  value       = aws_ecs_cluster.this.arn
}

output "task_definition_arn" {
  description = "ARN da revisão registrada da task definition Fargate."
  value       = aws_ecs_task_definition.this.arn
}

output "service_name" {
  description = "Nome do serviço ECS."
  value       = aws_ecs_service.this.name
}

output "service_arn" {
  description = "ARN do serviço ECS."
  value       = aws_ecs_service.this.arn
}

output "log_group_name" {
  description = "Nome do grupo de logs."
  value       = aws_cloudwatch_log_group.this.name
}

output "log_group_arn" {
  description = "ARN do grupo de logs."
  value       = aws_cloudwatch_log_group.this.arn
}

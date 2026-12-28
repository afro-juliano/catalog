output "execution_role_arn" {
  description = "ARN da role de execução da tarefa ECS."
  value       = aws_iam_role.execution.arn
}

output "execution_role_name" {
  description = "Nome da role de execução da tarefa ECS."
  value       = aws_iam_role.execution.name
}

output "task_role_arn" {
  description = "ARN da role de runtime da tarefa ECS."
  value       = aws_iam_role.task.arn
}

output "task_role_name" {
  description = "Nome da role de runtime da tarefa ECS."
  value       = aws_iam_role.task.name
}

output "execution_policy_arn" {
  description = "ARN da política gerenciada da role de execução."
  value       = aws_iam_policy.execution.arn
}

output "task_policy_arn" {
  description = "ARN da política gerenciada da role de runtime."
  value       = aws_iam_policy.task.arn
}

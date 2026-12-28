output "state_bucket_name" {
  description = "Nome do bucket S3 de estado remoto Terraform (com lock nativo via use_lockfile)."
  value       = aws_s3_bucket.terraform_state.bucket
}

output "state_bucket_arn" {
  description = "ARN do bucket S3 de estado remoto Terraform."
  value       = aws_s3_bucket.terraform_state.arn
}

output "github_oidc_provider_arn" {
  description = "ARN do provedor OIDC do GitHub Actions."
  value       = aws_iam_openid_connect_provider.github.arn
}

output "github_actions_role_arn" {
  description = "ARN da role IAM assumida pelo GitHub Actions via OIDC."
  value       = aws_iam_role.github_actions.arn
}

output "budget_name" {
  description = "Nome do orçamento mensal de alerta no AWS Budgets."
  value       = aws_budgets_budget.lab_cost.name
}

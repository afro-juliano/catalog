output "bucket_name" {
  description = "Nome do bucket de imagens."
  value       = aws_s3_bucket.this.bucket
}

output "bucket_arn" {
  description = "ARN do bucket de imagens."
  value       = aws_s3_bucket.this.arn
}

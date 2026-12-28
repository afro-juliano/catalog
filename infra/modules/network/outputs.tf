output "vpc_id" {
  description = "Identificador da VPC do laboratório."
  value       = aws_vpc.this.id
}

output "public_subnet_id" {
  description = "Identificador da subnet pública única."
  value       = aws_subnet.public.id
}

output "internet_gateway_id" {
  description = "Identificador do Internet Gateway."
  value       = aws_internet_gateway.this.id
}

output "route_table_id" {
  description = "Identificador da tabela de rotas pública."
  value       = aws_route_table.public.id
}

output "security_group_id" {
  description = "Identificador do security group restrito da aplicação."
  value       = aws_security_group.app.id
}

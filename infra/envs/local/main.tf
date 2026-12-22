terraform {
  required_version = "1.17.3"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.22.0"
    }
  }
}

provider "aws" {
  region                 = "us-east-1"
  s3_use_path_style      = true
  skip_region_validation = true

  endpoints {
    ec2  = "https://127.0.0.1:9297"
    ecr  = "https://127.0.0.1:9297"
    ecs  = "https://127.0.0.1:9297"
    iam  = "https://127.0.0.1:9297"
    logs = "https://127.0.0.1:9297"
    s3   = "https://127.0.0.1:9297"
    sts  = "https://127.0.0.1:9297"
  }
}

locals {
  tags = {
    Project     = "catalog"
    Environment = "local"
    Owner       = "catalog-local"
    ManagedBy   = "Terraform"
  }
}

module "image_bucket" {
  source = "../../modules/image_bucket"

  bucket_name = "catalog-local-images"
  tags        = local.tags
}

module "app_repository" {
  source = "../../modules/app_repository"

  repository_name = "catalog-local/app"
  tags            = local.tags
}

module "app_log_group" {
  source = "../../modules/app_log_group"

  log_group_name = "/catalog/local/app"
  tags           = local.tags
}

module "network" {
  source = "../../modules/network"

  name_prefix   = "catalog-local"
  operator_cidr = "192.0.2.1/32"
  tags          = local.tags
}

module "ecs_iam" {
  source = "../../modules/ecs_iam"

  name_prefix        = "catalog-local"
  ecr_repository_arn = module.app_repository.repository_arn
  log_group_arn      = module.app_log_group.log_group_arn
  image_bucket_arn   = module.image_bucket.bucket_arn
  tags               = local.tags
}

module "ecs_service" {
  source = "../../modules/ecs_service"

  cluster_name       = "catalog-local-cluster"
  task_family        = "catalog-local-app"
  service_name       = "catalog-local-service"
  aws_region         = "us-east-1"
  execution_role_arn = module.ecs_iam.execution_role_arn
  task_role_arn      = module.ecs_iam.task_role_arn
  public_subnet_id   = module.network.public_subnet_id
  security_group_id  = module.network.security_group_id
  log_group_name     = module.app_log_group.log_group_name
  app_image          = "${module.app_repository.repository_url}:local-smoke"
  app_env            = "local"
  postgres_password  = "catalog-local-ephemeral"
  tags               = local.tags
}

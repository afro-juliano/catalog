terraform {
  required_version = "1.17.3"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.22.0"
    }
  }

  backend "s3" {
    use_lockfile = true
  }
}

provider "aws" {
  region = var.region
}

locals {
  tags = {
    Project     = "catalog"
    Environment = "lab"
    Owner       = var.owner
    ManagedBy   = "Terraform"
  }
}

module "image_bucket" {
  source = "../../modules/image_bucket"

  bucket_name = "${var.name_prefix}-images"
  tags        = local.tags
}

module "app_repository" {
  source = "../../modules/app_repository"

  repository_name = "${var.name_prefix}/app"
  tags            = local.tags
}

module "app_log_group" {
  source = "../../modules/app_log_group"

  log_group_name = "/${var.name_prefix}/app"
  tags           = local.tags
}

module "network" {
  source = "../../modules/network"

  name_prefix       = var.name_prefix
  availability_zone = var.availability_zone
  operator_cidr     = var.operator_cidr
  tags              = local.tags
}

module "ecs_iam" {
  source = "../../modules/ecs_iam"

  name_prefix        = var.name_prefix
  ecr_repository_arn = module.app_repository.repository_arn
  log_group_arn      = module.app_log_group.log_group_arn
  image_bucket_arn   = module.image_bucket.bucket_arn
  tags               = local.tags
}

module "ecs_service" {
  source = "../../modules/ecs_service"

  cluster_name       = "${var.name_prefix}-cluster"
  task_family        = "${var.name_prefix}-app"
  service_name       = "${var.name_prefix}-service"
  aws_region         = var.region
  execution_role_arn = module.ecs_iam.execution_role_arn
  task_role_arn      = module.ecs_iam.task_role_arn
  public_subnet_id   = module.network.public_subnet_id
  security_group_id  = module.network.security_group_id
  log_group_name     = module.app_log_group.log_group_name
  app_image          = "${module.app_repository.repository_url}:${var.app_image_tag}"
  app_env            = "lab"
  postgres_password  = var.postgres_password
  tags               = local.tags
}

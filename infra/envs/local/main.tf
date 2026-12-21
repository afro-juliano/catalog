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
    ecr  = "https://127.0.0.1:9297"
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

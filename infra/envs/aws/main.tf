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

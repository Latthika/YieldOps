terraform {
  required_version = ">= 1.6, < 2.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.90"
    }
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = {
      Project      = var.name
      Environment  = "staging"
      ManagedBy    = "Terraform"
      DeploymentId = var.deployment_id
    }
  }
}

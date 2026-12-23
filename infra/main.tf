terraform {
  required_version = ">= 1.15"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.23"
    }
  }
}

provider "aws" {
  region = var.region

  # Stop with an error if the laptop is logged in to a different account.
  allowed_account_ids = [var.account_id]

  # Added to every resource, so costs can be traced back to this project.
  default_tags {
    tags = {
      Project     = var.project
      Environment = "demo"
      ManagedBy   = "terraform"
    }
  }
}

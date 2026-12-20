provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.aws_account_id]

  default_tags {
    tags = {
      Project     = var.project_name
      Environment = "learning"
      ManagedBy   = "Terraform"
      Phase       = "10"
      Temporary   = "true"
    }
  }
}
variable "create_github_oidc_provider" {
  description = "Create a project-managed GitHub OIDC provider."
  type        = bool
  default     = false
}

variable "github_repository" {
  description = "Authorized GitHub repository."
  type        = string
  default     = "lastillo51/dc-tennis-connect"
}

resource "aws_iam_openid_connect_provider" "github" {
  count = var.create_github_oidc_provider ? 1 : 0

  url = "https://token.actions.githubusercontent.com"

  client_id_list = [
    "sts.amazonaws.com"
  ]
}

locals {
  github_oidc_provider_arn = (
    var.create_github_oidc_provider
    ? aws_iam_openid_connect_provider.github[0].arn
    : "arn:${data.aws_partition.current.partition}:iam::${var.aws_account_id}:oidc-provider/token.actions.githubusercontent.com"
  )
}

data "aws_iam_policy_document" "github_assume_role" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [local.github_oidc_provider_arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"

      values = [
        "repo:${var.github_repository}:ref:refs/heads/infra/aws-cloud-deployment"
      ]
    }
  }
}

resource "aws_iam_role" "github_deployment" {
  name                 = "${var.project_name}-github-deployment"
  assume_role_policy   = data.aws_iam_policy_document.github_assume_role.json
  max_session_duration = 3600
}

output "github_deployment_role_arn" {
  description = "GitHub Actions deployment role ARN."
  value       = aws_iam_role.github_deployment.arn
}
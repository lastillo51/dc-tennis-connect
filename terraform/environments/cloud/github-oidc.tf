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

variable "github_repository_owner_id" {
  description = "Immutable numeric GitHub repository owner ID."
  type        = string
  default     = "88683577"
}

variable "github_repository_id" {
  description = "Immutable numeric GitHub repository ID."
  type        = string
  default     = "1425057161"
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

  github_repository_owner = split("/", var.github_repository)[0]
  github_repository_name  = split("/", var.github_repository)[1]

  github_oidc_subject = join("", [
    "repo:",
    local.github_repository_owner,
    "@",
    var.github_repository_owner_id,
    "/",
    local.github_repository_name,
    "@",
    var.github_repository_id,
    ":ref:refs/heads/infra/aws-cloud-deployment"
  ])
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
      values   = [local.github_oidc_subject]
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
resource "aws_ssm_document" "deploy_application" {
  name            = "${var.project_name}-deploy"
  document_type   = "Command"
  document_format = "JSON"

  content = jsonencode({
    schemaVersion = "2.2"
    description   = "Deploy a versioned DC Tennis Connect image"

    parameters = {
      ImageDigest = {
        type           = "String"
        description    = "Immutable ECR image digest"
        allowedPattern = "^sha256:[a-f0-9]{64}$"
      }
    }

    mainSteps = [
      {
        action = "aws:runShellScript"
        name   = "deployApplication"

        inputs = {
          timeoutSeconds = "900"

          runCommand = [
            "set -eu",
            "/opt/dc-tennis-connect/release.sh '{{ ImageDigest }}'"
          ]
        }
      }
    ]
  })
}

data "aws_iam_policy_document" "github_deployment" {
  statement {
    sid       = "AuthenticateToECR"
    effect    = "Allow"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }

  statement {
    sid    = "PublishProjectImages"
    effect = "Allow"

    actions = [
      "ecr:BatchCheckLayerAvailability",
      "ecr:BatchGetImage",
      "ecr:GetDownloadUrlForLayer",
      "ecr:InitiateLayerUpload",
      "ecr:UploadLayerPart",
      "ecr:CompleteLayerUpload",
      "ecr:PutImage",
      "ecr:DescribeImages"
    ]

    resources = [
      aws_ecr_repository.application.arn
    ]
  }

  statement {
    sid    = "ExecuteProjectDeploymentDocument"
    effect = "Allow"

    actions = [
      "ssm:SendCommand"
    ]

    resources = [
      aws_ssm_document.deploy_application.arn
    ]
  }

  statement {
    sid    = "DeployOnlyToProjectInstance"
    effect = "Allow"

    actions = [
      "ssm:SendCommand"
    ]

    resources = [
      for instance in aws_instance.application :
      instance.arn
    ]
  }

  statement {
    sid    = "ReadDeploymentStatus"
    effect = "Allow"

    actions = [
      "ssm:GetCommandInvocation",
      "ssm:DescribeInstanceInformation",
      "ec2:DescribeInstances"
    ]

    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "github_deployment" {
  name   = "${var.project_name}-github-deployment"
  role   = aws_iam_role.github_deployment.id
  policy = data.aws_iam_policy_document.github_deployment.json
}

output "deployment_document_name" {
  description = "Restricted SSM deployment command document."
  value       = aws_ssm_document.deploy_application.name
}
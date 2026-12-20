data "aws_partition" "current" {}

data "aws_iam_policy_document" "ec2_assume_role" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "ec2" {
  name               = "${var.project_name}-ec2-role"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume_role.json
}

resource "aws_iam_instance_profile" "ec2" {
  name = "${var.project_name}-ec2-profile"
  role = aws_iam_role.ec2.name
}

resource "aws_iam_role_policy_attachment" "ssm" {
  role = aws_iam_role.ec2.name

  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

data "aws_iam_policy_document" "workload" {
  statement {
    sid       = "ECRAuthentication"
    effect    = "Allow"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }

  statement {
    sid    = "PullProjectImages"
    effect = "Allow"

    actions = [
      "ecr:BatchCheckLayerAvailability",
      "ecr:BatchGetImage",
      "ecr:GetDownloadUrlForLayer",
    ]

    resources = [
      aws_ecr_repository.application.arn
    ]
  }

  statement {
    sid    = "ReadProjectConfiguration"
    effect = "Allow"

    actions = [
      "ssm:GetParameter",
      "ssm:GetParameters",
    ]

    resources = [
      "arn:${data.aws_partition.current.partition}:ssm:${var.aws_region}:${var.aws_account_id}:parameter/${var.project_name}/cloud/*"
    ]
  }

  statement {
    sid    = "DecryptProjectParameters"
    effect = "Allow"

    actions = ["kms:Decrypt"]

    resources = [
      "arn:${data.aws_partition.current.partition}:kms:${var.aws_region}:${var.aws_account_id}:key/*"
    ]

    condition {
      test     = "StringEquals"
      variable = "kms:ViaService"
      values   = ["ssm.${var.aws_region}.amazonaws.com"]
    }

    condition {
      test     = "StringLike"
      variable = "kms:EncryptionContext:PARAMETER_ARN"

      values = [
        "arn:${data.aws_partition.current.partition}:ssm:${var.aws_region}:${var.aws_account_id}:parameter/${var.project_name}/cloud/*"
      ]
    }
  }

  statement {
    sid    = "ListProjectBackups"
    effect = "Allow"

    actions = ["s3:ListBucket"]

    resources = [
      aws_s3_bucket.backups.arn
    ]

    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["postgresql", "postgresql/*"]
    }
  }

  statement {
    sid    = "ReadWriteProjectBackups"
    effect = "Allow"

    actions = [
      "s3:GetObject",
      "s3:PutObject",
    ]

    resources = [
      "${aws_s3_bucket.backups.arn}/postgresql/*"
    ]
  }

  statement {
    sid    = "WriteProjectLogs"
    effect = "Allow"

    actions = [
      "logs:CreateLogStream",
      "logs:PutLogEvents",
    ]

    resources = [
      "${aws_cloudwatch_log_group.application.arn}:log-stream:*"
    ]
  }

  statement {
    sid    = "DescribeProjectLogStreams"
    effect = "Allow"

    actions = ["logs:DescribeLogStreams"]

    resources = [
      aws_cloudwatch_log_group.application.arn,
      "${aws_cloudwatch_log_group.application.arn}:*"
    ]
  }
}

resource "aws_iam_role_policy" "workload" {
  name   = "${var.project_name}-workload"
  role   = aws_iam_role.ec2.id
  policy = data.aws_iam_policy_document.workload.json
}
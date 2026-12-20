resource "aws_cloudwatch_log_group" "application" {
  name              = "/dc-tennis-connect/cloud/application"
  retention_in_days = var.log_retention_days

  tags = {
    Name = "${var.project_name}-application-logs"
  }
}
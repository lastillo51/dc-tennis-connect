output "vpc_id" {
  description = "Project VPC identifier."
  value       = aws_vpc.main.id
}

output "public_subnet_id" {
  description = "Project subnet identifier."
  value       = aws_subnet.public.id
}

output "availability_zone" {
  description = "Selected availability zone."
  value       = aws_subnet.public.availability_zone
}

output "security_group_id" {
  description = "Application security group."
  value       = aws_security_group.application.id
}

output "ec2_role_name" {
  description = "EC2 workload IAM role."
  value       = aws_iam_role.ec2.name
}

output "ecr_repository_url" {
  description = "Private application container repository."
  value       = aws_ecr_repository.application.repository_url
}

output "backup_bucket_name" {
  description = "S3 database backup bucket."
  value       = aws_s3_bucket.backups.id
}

output "cloudwatch_log_group" {
  description = "Application CloudWatch log group."
  value       = aws_cloudwatch_log_group.application.name
}

output "selected_ami_id" {
  description = "Selected Ubuntu AMI."
  value       = local.selected_ami_id
}

output "compute_enabled" {
  description = "Whether application compute is provisioned."
  value       = var.enable_compute
}

output "instance_id" {
  description = "EC2 instance identifier, if enabled."
  value       = try(aws_instance.application[0].id, null)
}

output "instance_public_ip" {
  description = "Public IPv4 address, if compute is enabled."
  value       = try(aws_instance.application[0].public_ip, null)
}
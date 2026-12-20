variable "aws_region" {
  description = "AWS deployment region."
  type        = string
  default     = "us-east-1"
}

variable "aws_account_id" {
  description = "Expected AWS account ID."
  type        = string

  validation {
    condition     = can(regex("^[0-9]{12}$", var.aws_account_id))
    error_message = "AWS account ID must contain 12 digits."
  }
}

variable "project_name" {
  description = "Project resource name prefix."
  type        = string
  default     = "dc-tennis-connect"
}

variable "vpc_cidr" {
  description = "CIDR block for the project VPC."
  type        = string
  default     = "10.20.0.0/16"
}

variable "public_subnet_cidr" {
  description = "CIDR block for the public subnet."
  type        = string
  default     = "10.20.1.0/24"
}

variable "enable_compute" {
  description = "Whether to launch the billable EC2 instance."
  type        = bool
  default     = false
}

variable "instance_type" {
  description = "EC2 instance type."
  type        = string
  default     = "t3.small"

  validation {
    condition = contains(
      ["t3.small", "t3.medium"],
      var.instance_type
    )
    error_message = "Use an approved cost-conscious instance type."
  }
}

variable "root_volume_size" {
  description = "Encrypted root volume size in GiB."
  type        = number
  default     = 25

  validation {
    condition = (
      var.root_volume_size >= 20 &&
      var.root_volume_size <= 40
    )
    error_message = "Root volume must be between 20 and 40 GiB."
  }
}

variable "ubuntu_ami_id" {
  description = "Optional pinned Ubuntu 24.04 AMD64 AMI ID."
  type        = string
  default     = null
}

variable "allowed_https_cidrs" {
  description = "Explicit IPv4 CIDRs permitted to access HTTPS."
  type        = set(string)
  default     = []

  validation {
    condition = alltrue([
      for cidr in var.allowed_https_cidrs :
      can(cidrnetmask(cidr)) && cidr != "0.0.0.0/0"
    ])
    error_message = "Use restricted IPv4 CIDRs, not unrestricted internet access."
  }
}

variable "log_retention_days" {
  description = "CloudWatch log retention period."
  type        = number
  default     = 7

  validation {
    condition     = contains([1, 3, 5, 7, 14], var.log_retention_days)
    error_message = "Select an approved short log retention period."
  }
}
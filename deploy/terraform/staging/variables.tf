variable "region" {
  type    = string
  default = "us-east-1"
  validation {
    condition     = var.region == "us-east-1"
    error_message = "Only us-east-1 is approved."
  }
  validation {
    condition     = can(regex("^[a-z]{2}(-[a-z]+)+-[0-9]+$", var.region))
    error_message = "Provide a valid AWS region name."
  }
}

variable "availability_zone" {
  type        = string
  description = "Availability Zone for the staging subnet."
  default     = "us-east-1d"

  validation {
    condition     = can(regex("^us-east-1[a-z]$", var.availability_zone))
    error_message = "Choose a standard Availability Zone in us-east-1."
  }
}

variable "name" {
  type    = string
  default = "yieldops"
  validation {
    condition     = var.name == "yieldops"
    error_message = "Use the fixed project name yieldops."
  }
}

data "aws_ami" "approved" {
  owners = ["amazon"]
  filter {
    name   = "image-id"
    values = [var.ami_id]
  }
  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-x86_64"]
  }
  filter {
    name   = "architecture"
    values = ["x86_64"]
  }
}

variable "ami_id" {
  type        = string
  description = "Region-specific Amazon Linux 2023 x86_64 AMI ID."
  validation {
    condition     = can(regex("^ami-[0-9a-f]+$", var.ami_id))
    error_message = "Provide a valid AMI ID."
  }
}

variable "instance_type" {
  type    = string
  default = "t3.small"
  validation {
    condition     = var.instance_type == "t3.small"
    error_message = "Only t3.small is approved for staging."
  }
}

variable "secret_parameter_name" {
  type        = string
  description = "Existing SSM SecureString parameter name containing the API bearer key."
  validation {
    condition     = var.secret_parameter_name == "/yieldops/staging/api-key"
    error_message = "Provide an absolute SSM parameter name."
  }
}

variable "image_digest" {
  type        = string
  default     = ""
  description = "Immutable ECR image digest, required before planning the host."
  validation {
    condition     = var.image_digest == "" || can(regex("^sha256:[a-f0-9]{64}$", var.image_digest))
    error_message = "Use an immutable sha256 image digest."
  }
}

variable "role_arn" {
  type = string
  validation {
    condition     = can(regex("^arn:aws:iam::[0-9]{12}:role/yieldops-staging-host$", var.role_arn))
    error_message = "Use the administrator-created staging runtime role."
  }
}

variable "instance_profile_name" {
  type    = string
  default = "yieldops-staging-host"
  validation {
    condition     = var.instance_profile_name == "yieldops-staging-host"
    error_message = "Use the fixed staging instance profile."
  }
}

variable "deployment_id" {
  type        = string
  description = "Unique owner identifier for this approved staging deployment."
  validation {
    condition     = can(regex("^v04-[a-f0-9]{16}$", var.deployment_id))
    error_message = "Use v04- followed by 16 lowercase hex characters."
  }
}

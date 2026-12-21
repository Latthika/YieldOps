variable "region" {
  type    = string
  default = "us-east-1"
  validation {
    condition     = can(regex("^[a-z]{2}(-[a-z]+)+-[0-9]+$", var.region))
    error_message = "Provide a valid AWS region name."
  }
}

variable "name" {
  type    = string
  default = "yieldops"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,24}$", var.name))
    error_message = "Use 2–25 lowercase letters, digits or hyphens, starting with a letter."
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
}

variable "secret_parameter_name" {
  type        = string
  description = "Existing SSM SecureString parameter name containing the API bearer key."
  validation {
    condition     = can(regex("^/[a-zA-Z0-9_./-]+$", var.secret_parameter_name))
    error_message = "Provide an absolute SSM parameter name."
  }
}

variable "image_digest" {
  type        = string
  default     = ""
  description = "ECR image digest. Empty creates the registry and host without starting the API."
  validation {
    condition     = var.image_digest == "" || can(regex("^sha256:[a-f0-9]{64}$", var.image_digest))
    error_message = "Use an immutable sha256 image digest."
  }
}

variable "account_id" {
  description = "AWS account that is allowed to receive these resources"
  type        = string
}

variable "alert_email" {
  description = "Email address that receives the budget alerts"
  type        = string
}

variable "region" {
  description = "AWS region"
  type        = string
  default     = "ap-southeast-2"
}

variable "project" {
  description = "Name used for resources and tags"
  type        = string
  default     = "payment-switching"
}

variable "budget_limit_usd" {
  description = "Monthly spending limit in US dollars"
  type        = number
  default     = 20
}

variable "instance_type" {
  description = "Server size. 8 GB of memory is needed for Kafka and Kubernetes"
  type        = string
  default     = "m7i-flex.large"
}

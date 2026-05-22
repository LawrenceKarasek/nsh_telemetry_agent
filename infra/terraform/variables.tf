variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "name" {
  type    = string
  default = "telemetry"
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "container_image" {
  type        = string
  description = "ECR image URI for worker container"
}

variable "worker_cpu" {
  type    = number
  default = 512
}

variable "worker_memory" {
  type    = number
  default = 1024
}

variable "desired_count" {
  type    = number
  default = 1
}

variable "min_count" {
  type    = number
  default = 1
}

variable "max_count" {
  type    = number
  default = 5
}

variable "schedule_expression" {
  type    = string
  default = "rate(5 minutes)"
}

variable "default_window_minutes" {
  type    = number
  default = 5
}

variable "tenant_id" {
  type        = string
  description = "Default tenant to schedule"
}

variable "create_timestream" {
  type    = bool
  default = true
}
locals {
  prefix = "${var.name}-${var.environment}"

  common_tags = {
    Project     = var.name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
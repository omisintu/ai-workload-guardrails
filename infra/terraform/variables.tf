####################################################################################################
# AI Workload Guardrail - Terraform Variables
####################################################################################################

variable "aws_region" {
  description = "AWS region for deployment"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "prod"
}

variable "project_name" {
  description = "Project name for resource naming"
  type        = string
  default     = "ai-guardrail"
}

####################################################################################################
# VPC & NETWORKING
####################################################################################################

variable "vpc_cidr" {
  description = "CIDR block for VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "public_subnets_cidr" {
  description = "CIDR blocks for public subnets"
  type        = list(string)
  default     = ["10.0.1.0/24", "10.0.2.0/24"]
}

variable "private_subnets_cidr" {
  description = "CIDR blocks for private subnets"
  type        = list(string)
  default     = ["10.0.10.0/24", "10.0.11.0/24"]
}

variable "availability_zones" {
  description = "Availability zones"
  type        = list(string)
  default     = ["us-east-1a", "us-east-1b"]
}

####################################################################################################
# DATABASE
####################################################################################################

variable "database_name" {
  description = "Database name"
  type        = string
  default     = "guardrail"
  sensitive   = true
}

variable "db_username" {
  description = "Database username"
  type        = string
  default     = "guardrail"
  sensitive   = true
}

variable "rds_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.large"  # For production, use db.r6i.xlarge or higher for performance
}

variable "rds_allocated_storage" {
  description = "Initial allocated storage in GB"
  type        = number
  default     = 100
}

variable "rds_max_allocated_storage" {
  description = "Maximum allocated storage for auto-scaling (GB)"
  type        = number
  default     = 1000
}

variable "enable_multi_az" {
  description = "Enable Multi-AZ deployment"
  type        = bool
  default     = true
}

variable "backup_retention_period" {
  description = "Number of days to retain backups"
  type        = number
  default     = 30
}

####################################################################################################
# REDIS
####################################################################################################

variable "redis_node_type" {
  description = "Redis node type"
  type        = string
  default     = "cache.t3.large"  # For production, use cache.r6g.xlarge or higher
}

variable "redis_num_nodes" {
  description = "Number of Redis nodes"
  type        = number
  default     = 3
}

variable "redis_enable_failover" {
  description = "Enable automatic failover"
  type        = bool
  default     = true
}

####################################################################################################
# ECS
####################################################################################################

variable "backend_image_uri" {
  description = "Docker image URI for backend"
  type        = string
  # Example: "123456789012.dkr.ecr.us-east-1.amazonaws.com/ai-guardrail-backend:latest"
}

variable "frontend_image_uri" {
  description = "Docker image URI for frontend"
  type        = string
  # Example: "123456789012.dkr.ecr.us-east-1.amazonaws.com/ai-guardrail-frontend:latest"
}

variable "backend_container_cpu" {
  description = "CPU units for backend container (256 = 0.25 vCPU)"
  type        = number
  default     = 1024  # 1 vCPU
}

variable "backend_container_memory" {
  description = "Memory for backend container in MB"
  type        = number
  default     = 2048  # 2 GB
}

variable "backend_desired_count" {
  description = "Desired number of backend tasks"
  type        = number
  default     = 2
}

variable "backend_min_capacity" {
  description = "Minimum number of backend tasks"
  type        = number
  default     = 2
}

variable "backend_max_capacity" {
  description = "Maximum number of backend tasks"
  type        = number
  default     = 10
}

variable "frontend_container_cpu" {
  description = "CPU units for frontend container"
  type        = number
  default     = 512  # 0.5 vCPU
}

variable "frontend_container_memory" {
  description = "Memory for frontend container in MB"
  type        = number
  default     = 1024  # 1 GB
}

variable "frontend_desired_count" {
  description = "Desired number of frontend tasks"
  type        = number
  default     = 2
}

####################################################################################################
# AUTO-SCALING
####################################################################################################

variable "scale_up_cpu_threshold" {
  description = "CPU threshold to scale up (%)"
  type        = number
  default     = 70
}

variable "scale_down_cpu_threshold" {
  description = "CPU threshold to scale down (%)"
  type        = number
  default     = 30
}

####################################################################################################
# APPLICATION CONFIGURATION
####################################################################################################

variable "log_level" {
  description = "Application log level"
  type        = string
  default     = "INFO"
}

variable "log_retention_days" {
  description = "CloudWatch log retention in days"
  type        = number
  default     = 30
}

variable "upstream_base_url" {
  description = "Upstream LLM provider base URL"
  type        = string
  default     = "https://api.openai.com/v1"
}

variable "upstream_provider" {
  description = "Upstream LLM provider (openai, bedrock, ollama)"
  type        = string
  default     = "openai"
}

variable "slack_webhook_url" {
  description = "Slack webhook URL for alerts"
  type        = string
  sensitive   = true
  default     = ""
}

####################################################################################################
# SSL/TLS
####################################################################################################

variable "ssl_certificate_arn" {
  description = "ARN of SSL certificate in ACM"
  type        = string
  # Example: "arn:aws:acm:us-east-1:123456789012:certificate/12345678-1234-1234-1234-123456789012"
}

####################################################################################################
# ALERTING
####################################################################################################

variable "alert_email" {
  description = "Email address for CloudWatch alerts"
  type        = string
  default     = "ops@example.com"
}


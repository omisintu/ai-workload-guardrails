aws_region  = "us-east-1"
environment = "production"
app_name    = "ai-guardrail"

db_allocated_storage    = 100
db_instance_class       = "db.t3.medium"
db_engine_version       = "16.1"
db_username             = "guardrail"
db_password             = "Omisintu@123!"

redis_node_type         = "cache.t3.micro"
redis_num_cache_nodes   = 1
redis_engine_version    = "7.0"
redis_port              = 6379

ecs_task_cpu            = 1024
ecs_task_memory         = 2048
app_min_capacity        = 2
app_max_capacity        = 10
app_desired_count       = 2

backend_image           = "ai-guardrail/backend:latest"
frontend_image          = "ai-guardrail/frontend:latest"

common_tags = {
  Environment = "production"
  Application = "ai-guardrail"
  ManagedBy   = "Terraform"
}

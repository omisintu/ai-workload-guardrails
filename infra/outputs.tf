# Terraform outputs for infrastructure deployment
# Reference these values in client configuration

output "alb_dns_name" {
  description = "DNS name of the Application Load Balancer"
  value       = aws_lb.main.dns_name
}

output "alb_arn" {
  description = "ARN of the Application Load Balancer"
  value       = aws_lb.main.arn
}

output "rds_endpoint" {
  description = "RDS cluster endpoint for database connections"
  value       = aws_rds_cluster.postgres.endpoint
  sensitive   = false
}

output "rds_reader_endpoint" {
  description = "RDS read replica endpoint for read-only queries"
  value       = aws_rds_cluster.postgres.reader_endpoint
  sensitive   = false
}

output "redis_endpoint" {
  description = "ElastiCache Redis endpoint address"
  value       = aws_elasticache_cluster.redis.cache_nodes[0].address
  sensitive   = false
}

output "redis_port" {
  description = "ElastiCache Redis port number"
  value       = aws_elasticache_cluster.redis.port
}

output "ecs_cluster_name" {
  description = "ECS cluster name"
  value       = aws_ecs_cluster.main.name
}

output "ecs_service_name" {
  description = "ECS service name"
  value       = aws_ecs_service.main.name
}

output "cloudwatch_log_group" {
  description = "CloudWatch log group for ECS container logs"
  value       = aws_cloudwatch_log_group.ecs.name
}

output "secrets_manager_secret_arn" {
  description = "ARN of the Secrets Manager secret for application configuration"
  value       = aws_secretsmanager_secret.guardrail_secrets.arn
}

output "ecs_task_execution_role_arn" {
  description = "ARN of ECS task execution role (for pulling images and secrets)"
  value       = aws_iam_role.ecs_task_execution_role.arn
}

output "ecs_task_role_arn" {
  description = "ARN of ECS task role (for STS assume_role)"
  value       = aws_iam_role.ecs_task_role.arn
}

output "vpc_id" {
  description = "VPC ID"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Private subnet IDs for ECS/RDS/Redis"
  value       = [aws_subnet.private_a.id, aws_subnet.private_b.id]
}

output "public_subnet_ids" {
  description = "Public subnet IDs for ALB"
  value       = [aws_subnet.public_a.id, aws_subnet.public_b.id]
}

output "nat_gateway_ip" {
  description = "NAT Gateway public IP address"
  value       = aws_eip.nat.public_ip
}

output "gateway_connection_string" {
  description = "OpenAI-compatible gateway endpoint for agents"
  value       = "http://${aws_lb.main.dns_name}/v1"
}

output "gateway_websocket_endpoint" {
  description = "WebSocket endpoint for real-time audit log streaming"
  value       = "ws://${aws_lb.main.dns_name}/ws"
}

output "admin_api_endpoint" {
  description = "Admin control plane API endpoint"
  value       = "http://${aws_lb.main.dns_name}/v1/admin"
}

output "health_check_url" {
  description = "Health check endpoint for monitoring"
  value       = "http://${aws_lb.main.dns_name}/health"
}

output "deployment_summary" {
  description = "Summary of deployed resources"
  value = {
    region                    = var.region
    app_name                  = var.app_name
    environment               = var.environment
    alb_dns_name              = aws_lb.main.dns_name
    rds_endpoint              = aws_rds_cluster.postgres.endpoint
    redis_endpoint            = aws_elasticache_cluster.redis.cache_nodes[0].address
    ecs_cluster               = aws_ecs_cluster.main.name
    ecs_desired_count         = var.desired_count
    ecs_task_cpu              = var.task_cpu
    ecs_task_memory           = var.task_memory
    rds_instance_class        = aws_rds_cluster_instance.postgres.instance_class
    redis_node_type           = aws_elasticache_cluster.redis.node_type
    cloudwatch_log_group      = aws_cloudwatch_log_group.ecs.name
    cloudwatch_retention_days = var.log_retention_days
  }
}

output "quick_start_commands" {
  description = "Quick start commands for testing the deployment"
  value = {
    health_check = "curl http://${aws_lb.main.dns_name}/health"
    admin_metrics = "curl http://${aws_lb.main.dns_name}/v1/admin/metrics/summary"
    view_logs = "aws logs tail ${aws_cloudwatch_log_group.ecs.name} --follow"
    describe_ecs_tasks = "aws ecs list-tasks --cluster ${aws_ecs_cluster.main.name}"
  }
}

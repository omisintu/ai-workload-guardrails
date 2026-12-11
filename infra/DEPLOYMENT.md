# Terraform Deployment Guide

Complete AWS infrastructure as code for AI Workload Guardrail production deployment.

## Overview

This Terraform configuration deploys a production-grade guardrail proxy on AWS with:

- **ECS Fargate Cluster**: Auto-scaling containerized FastAPI application
- **RDS Aurora PostgreSQL 16**: Multi-AZ database with automated backups
- **ElastiCache Redis 7**: Atomic state management with Lua scripts
- **Application Load Balancer**: HTTPS termination with health checks
- **AWS Secrets Manager**: Encrypted credential storage
- **IAM Roles**: Least-privilege access control
- **CloudWatch**: Logs, monitoring, and observability
- **VPC & Networking**: Public/private subnets, NAT gateway, security groups

## Prerequisites

```bash
# Install Terraform
brew install terraform  # macOS
# or visit https://www.terraform.io/downloads.html

# Verify installation
terraform --version  # 1.6+

# Configure AWS credentials
aws configure
# or export AWS_PROFILE=your-profile
```

## Quick Start (5 minutes)

### 1. Create terraform.tfvars

```bash
cat > terraform.tfvars << 'EOF'
region              = "us-east-1"
app_name            = "ai-guardrail"
environment         = "production"
container_image     = "123456789.dkr.ecr.us-east-1.amazonaws.com/guardrail:latest"
container_port      = 8000
task_cpu            = 512
task_memory         = 1024
desired_count       = 2
db_username         = "guardrail_admin"
db_password         = "CHANGE_ME_SECURE_PASSWORD_MIN_32_CHARS"
slack_webhook_url   = "https://hooks.slack.com/services/YOUR/WEBHOOK/URL"
openai_api_key      = "sk-YOUR_OPENAI_KEY"
gateway_api_key     = "gk-YOUR_SECURE_GATEWAY_KEY"
EOF
```

**⚠️ Security Notes:**
- Use a strong password (min 32 chars, mix of upper/lower/numbers/symbols)
- Store `gateway_api_key` securely (save to password manager)
- Restrict Slack webhook to minimum permissions
- Use IAM roles instead of static credentials for AWS API key (optional upgrade)

### 2. Initialize & Deploy

```bash
# Initialize Terraform (downloads AWS provider plugins)
terraform init

# Review infrastructure changes
terraform plan

# Deploy infrastructure (10-15 minutes)
terraform apply

# Save outputs for later reference
terraform output > outputs.txt
```

### 3. Build & Push Docker Image

```bash
# From project root directory
docker build -t guardrail:latest .

# Create ECR repository (one-time)
aws ecr create-repository --repository-name guardrail --region us-east-1

# Get ECR login token
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin 123456789.dkr.ecr.us-east-1.amazonaws.com

# Tag and push image
docker tag guardrail:latest 123456789.dkr.ecr.us-east-1.amazonaws.com/guardrail:latest
docker push 123456789.dkr.ecr.us-east-1.amazonaws.com/guardrail:latest
```

### 4. Verify Deployment

```bash
# Wait 2-3 minutes for ECS tasks to stabilize
sleep 180

# Check ECS cluster status
aws ecs list-tasks --cluster ai-guardrail-production-cluster
aws ecs describe-tasks --cluster ai-guardrail-production-cluster \
  --tasks <task-arn> --query 'tasks[0].lastStatus'

# Get ALB DNS name
ALB_DNS=$(aws elbv2 describe-load-balancers \
  --query "LoadBalancers[?LoadBalancerName=='ai-guardrail-production-alb'].DNSName" \
  --output text)

# Test health endpoint
curl -X GET http://${ALB_DNS}/health
# Expected: 200 OK
```

## Infrastructure Details

### VPC & Networking

- **CIDR Block**: 10.0.0.0/16
- **Public Subnets**: 10.0.100.0/24 (us-east-1a), 10.0.101.0/24 (us-east-1b)
- **Private Subnets**: 10.0.1.0/24 (us-east-1a), 10.0.2.0/24 (us-east-1b)
- **NAT Gateway**: Outbound internet access from private subnets
- **Internet Gateway**: Inbound access to public subnets (ALB)

### Security Groups

| Group | Inbound | Outbound |
|-------|---------|----------|
| ALB | 80 (HTTP), 443 (HTTPS) from 0.0.0.0/0 | All traffic |
| ECS Tasks | 8000 from ALB SG | All traffic |
| RDS | 5432 from ECS Task SG | All traffic |
| Redis | 6379 from ECS Task SG | All traffic |

### ECS Fargate

- **Cluster Name**: `ai-guardrail-production-cluster`
- **Service Name**: `ai-guardrail-production-service`
- **Task Definition**: `ai-guardrail-production`
- **Task CPU**: 512 (0.5 vCPU)
- **Task Memory**: 1024 MB
- **Desired Count**: 2 (auto-scales 1-4)
- **Launch Type**: Fargate (serverless)
- **Network**: Private subnets, managed by ALB

### RDS Aurora PostgreSQL

- **Engine**: Aurora PostgreSQL 16.1
- **Instance Class**: db.t4g.small (burstable)
- **Multi-AZ**: Automatic failover enabled
- **Backup**: 7-day retention, automated backups
- **Encryption**: At-rest encryption enabled
- **Storage**: Aurora auto-scaling (10 GB → 128 GB)
- **Deletion Protection**: Enabled (require additional confirm to delete)

**To upgrade instance size:**
```bash
# Edit terraform.tfvars
# Change: aws_rds_cluster_instance.instance_class = "db.t4g.small" → "db.r6g.large"
terraform plan
terraform apply
```

### ElastiCache Redis

- **Engine**: Redis 7.0
- **Node Type**: cache.t4g.micro (burstable)
- **Nodes**: 1 (single-node)
- **Encryption**: At-rest enabled
- **Parameter Group**: default.redis7

**To upgrade to cluster mode (HA):**
```hcl
# Change in main.tf:
resource "aws_elasticache_cluster" "redis" {
  num_cache_nodes           = 1  # Change to 3 for cluster
  automatic_failover_enabled = true  # Cluster mode requires this
  ...
}
```

### Application Load Balancer

- **Type**: Application Load Balancer
- **Scheme**: internet-facing (public)
- **Subnets**: Public subnets (us-east-1a, 1b)
- **Health Check Path**: /health
- **Health Check Interval**: 30 seconds
- **Target Group**: HTTP 8000 (ECS containers)

**To enable HTTPS (after getting certificate):**
```hcl
# Add to aws_lb_listener
resource "aws_lb_listener" "https" {
  load_balancer_arn = aws_lb.main.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_certificate_arn = "arn:aws:acm:us-east-1:123456789:certificate/xxx"

  default_action {
    type            = "forward"
    target_group_arn = aws_lb_target_group.main.arn
  }
}
```

### IAM Roles

#### ECS Task Execution Role
Allows ECS to:
- Pull Docker images from ECR
- Write logs to CloudWatch
- Read secrets from Secrets Manager

**Permissions:**
- `ecr:*` - ECR access
- `logs:*` - CloudWatch Logs
- `secretsmanager:GetSecretValue` - Secrets Manager

#### ECS Task Role (Application)
Allows FastAPI container to:
- Assume customer guardrail roles via STS
- Write to CloudWatch Logs

**Permissions:**
- `sts:AssumeRole` - Scoped to resources tagged `guardrail=agent`
- `logs:*` - CloudWatch Logs

## Configuration Options

### Variables (terraform.tfvars)

```hcl
# AWS Region
region = "us-east-1"

# Application naming
app_name = "ai-guardrail"
environment = "production"

# Container configuration
container_image = "123456789.dkr.ecr.us-east-1.amazonaws.com/guardrail:latest"
container_port = 8000

# ECS task sizing
task_cpu = 512          # 0.25 vCPU = 256, 0.5 vCPU = 512, 1 vCPU = 1024
task_memory = 1024      # 512, 1024, 2048, 4096 MB

# Auto-scaling
desired_count = 2       # Initial task count (scales to 1-4)
log_retention_days = 7  # CloudWatch log retention

# Database
db_username = "guardrail_admin"
db_password = "CHANGE_ME_SECURE_PASSWORD_MIN_32_CHARS"

# Secrets
slack_webhook_url = "https://hooks.slack.com/services/YOUR/WEBHOOK"
openai_api_key = "sk-YOUR_OPENAI_KEY"
gateway_api_key = "gk-YOUR_SECURE_GATEWAY_KEY"
```

### Auto-Scaling Policies

Currently configured for:
- **Target CPU**: 70% utilization → scale to max 4 tasks
- **Target Memory**: 80% utilization → scale to max 4 tasks

To adjust:
```hcl
# In main.tf, find aws_appautoscaling_policy blocks
resource "aws_appautoscaling_policy" "ecs_policy_cpu" {
  ...
  target_tracking_scaling_policy_configuration {
    target_value = 70.0  # Change to 60.0 for more aggressive scaling
  }
}
```

## Deployment Outputs

After `terraform apply`, the following are displayed:

```bash
Outputs:

alb_dns_name = "ai-guardrail-production-alb-123456789.us-east-1.elb.amazonaws.com"
rds_endpoint = "ai-guardrail-production-postgres.xxxxx.us-east-1.rds.amazonaws.com"
redis_endpoint = "ai-guardrail-production-redis.xxxxx.ng.0001.use1.cache.amazonaws.com"
ecs_service_name = "ai-guardrail-production-service"
cloudwatch_log_group = "/ecs/ai-guardrail-production"
```

**Save these values** for:
- Pointing agents to ALB DNS name
- Database connection strings
- Monitoring and debugging

## Monitoring & Observability

### CloudWatch Logs

```bash
# Stream real-time logs
aws logs tail /ecs/ai-guardrail-production --follow

# Get logs from specific time range
aws logs filter-log-events \
  --log-group-name /ecs/ai-guardrail-production \
  --start-time $(date -d '1 hour ago' +%s)000 \
  --query 'events[*].[timestamp,message]'
```

### CloudWatch Metrics

Available metrics:
- `ECSServiceAverageCPUUtilization` - Task CPU usage
- `ECSServiceAverageMemoryUtilization` - Task memory usage
- `TargetResponseTime` - ALB response time
- `RequestCount` - Total requests
- `HTTPCode_Target_5XX_Count` - Server errors

### RDS Monitoring

```bash
# Get RDS cluster details
aws rds describe-db-clusters \
  --db-cluster-identifier ai-guardrail-production-postgres

# View enhanced monitoring metrics
aws cloudwatch get-metric-statistics \
  --namespace AWS/RDS \
  --metric-name CPUUtilization \
  --dimensions Name=DBClusterIdentifier,Value=ai-guardrail-production-postgres
```

### ElastiCache Monitoring

```bash
# Get Redis cluster details
aws elasticache describe-cache-clusters \
  --cache-cluster-id ai-guardrail-production-redis
```

## Updating the Deployment

### Update ECS Task Definition

When you rebuild the Docker image:

```bash
# Push new image to ECR
docker push 123456789.dkr.ecr.us-east-1.amazonaws.com/guardrail:latest

# ECS will automatically pull the latest image on next deployment
# (configure via ECS service deployment configuration)
```

### Update Infrastructure Configuration

```bash
# Edit terraform.tfvars with changes
nano terraform.tfvars

# Plan and apply changes
terraform plan
terraform apply
```

**Example: Scale up database**
```hcl
# Change in terraform.tfvars
aws_rds_cluster_instance.instance_class = "db.r6g.large"  # Larger instance

terraform plan  # Review changes
terraform apply  # Apply
```

## Disaster Recovery

### Backups

**RDS Automated Backups** (enabled):
- Retention: 7 days
- Automatic: Daily snapshots
- Restore: Point-in-time recovery

**Manual Backup:**
```bash
aws rds create-db-cluster-snapshot \
  --db-cluster-identifier ai-guardrail-production-postgres \
  --db-cluster-snapshot-identifier ai-guardrail-backup-$(date +%Y%m%d)
```

### Restore from Backup

```bash
# Create new cluster from snapshot
aws rds restore-db-cluster-from-snapshot \
  --db-cluster-identifier ai-guardrail-restored \
  --snapshot-identifier ai-guardrail-backup-20241210

# Update ECS task definition to point to new database
# Update terraform.tfvars with new RDS endpoint
terraform apply
```

### Failover

For RDS Multi-AZ, automatic failover occurs within 1-2 minutes if primary fails.

```bash
# Manual failover (for testing)
aws rds failover-db-cluster \
  --db-cluster-identifier ai-guardrail-production-postgres
```

## Security Hardening

### 1. Enable HTTPS on ALB

```hcl
# In main.tf, uncomment/add https listener
resource "aws_lb_listener" "https" {
  load_balancer_arn = aws_lb.main.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_certificate_arn = "arn:aws:acm:..."  # Request certificate via ACM
  default_action {
    type            = "forward"
    target_group_arn = aws_lb_target_group.main.arn
  }
}
```

### 2. Enable Redis TLS

```hcl
# In main.tf, update elasticache_cluster
resource "aws_elasticache_cluster" "redis" {
  ...
  transit_encryption_enabled = true
  transit_encryption_mode    = "preferred"  # or "required"
}
```

### 3. Enable RDS Enhanced Monitoring

Already configured in this Terraform. Review logs:

```bash
aws logs describe-log-groups | grep rds
```

### 4. Set up AWS Config & Compliance

Enable AWS Config to continuously monitor configuration compliance.

### 5. VPC Flow Logs

```hcl
# Add to main.tf
resource "aws_flow_log" "main" {
  iam_role_arn    = aws_iam_role.flow_log.arn
  log_destination = aws_cloudwatch_log_group.flow_log.arn
  traffic_type    = "ALL"
  vpc_id          = aws_vpc.main.id
}
```

## Cost Optimization

### Estimated Monthly Costs (us-east-1)
- **ECS Fargate**: 2 × $0.05/hr (0.5 vCPU, 1 GB) = ~$73
- **RDS Aurora**: db.t4g.small × 2 (Multi-AZ) = ~$150
- **ElastiCache**: cache.t4g.micro × 1 = ~$15
- **ALB**: ~$16 + data processing
- **Data Transfer**: ~$5-20 (depends on usage)

**Total: ~$260-300/month**

### Cost Reduction Options

1. **Single-AZ RDS** (dev/staging): Remove Multi-AZ (~-$75)
2. **Smaller EC2 instance**: db.t4g.micro (~-$75)
3. **Single ECS task**: desired_count = 1 (~-$36)
4. **Reserved Capacity**: 1-year commitments (~-30%)

## Cleanup

To destroy all infrastructure:

```bash
# WARNING: This will delete ALL resources including data
terraform destroy

# Confirm deletion
# Type "yes" when prompted
```

**Before destroying:**
- Backup RDS database
- Export audit logs
- Download CloudWatch logs
- Save any application state

## Troubleshooting

### ECS Task Won't Start

```bash
# Check task details
aws ecs describe-tasks \
  --cluster ai-guardrail-production-cluster \
  --tasks <task-arn> \
  --query 'tasks[0].[lastStatus,stoppedReason]'

# Check logs
aws logs tail /ecs/ai-guardrail-production --follow
```

Common issues:
- **OOM error**: Increase task_memory
- **Image pull failure**: Verify ECR image URL
- **Secret not found**: Check Secrets Manager policy

### RDS Connection Timeout

```bash
# Verify security group
aws ec2 describe-security-groups \
  --group-ids <rds-security-group-id>

# Verify RDS is running
aws rds describe-db-clusters \
  --db-cluster-identifier ai-guardrail-production-postgres
```

### ALB Not Routing

```bash
# Check target health
aws elbv2 describe-target-health \
  --target-group-arn <target-group-arn>

# Common fixes:
# 1. ECS task needs /health endpoint returning 200
# 2. Security group allows 8000 inbound from ALB
# 3. Task definition port mapping correct
```

## Support & Additional Resources

- **Terraform AWS Provider**: https://registry.terraform.io/providers/hashicorp/aws/latest
- **ECS Best Practices**: https://docs.aws.amazon.com/AmazonECS/latest/developerguide/
- **RDS Troubleshooting**: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Troubleshooting.html
- **AWS Security Best Practices**: https://docs.aws.amazon.com/security/

---

**Last Updated**: December 10, 2024  
**Status**: Production-Ready ✅

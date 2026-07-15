resource "aws_ecr_repository" "flav_terminal" {
  name         = "flav-terminal"
  force_delete = true
}

resource "aws_ecs_cluster" "flav_terminal_cluster" {
  name = "flav-terminal-cluster"
}

resource "aws_cloudwatch_log_group" "flav_terminal_logs" {
  name              = "/ecs/flav-terminal"
  retention_in_days = 1
}

resource "aws_iam_role" "ecs_task_execution_role" {
  name = "flav-fargate-exec-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole",
      Effect    = "Allow",
      Principal = { Service = "ecs-tasks.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "ecs_exec_policy" {
  role       = aws_iam_role.ecs_task_execution_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_ecs_task_definition" "flav_terminal_task" {
  family                   = "flav-terminal-task"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = "256"
  memory                   = "512"
  execution_role_arn       = aws_iam_role.ecs_task_execution_role.arn
  task_role_arn = aws_iam_role.ecs_task_execution_role.arn

  container_definitions = jsonencode([
    {
      name         = "flav-terminal"
      image        = "${aws_ecr_repository.flav_terminal.repository_url}:latest"
      essential    = true
      portMappings = [{ containerPort = 7681, protocol = "tcp" }]
      environment = [
        { name = "FLAV_API_URL", value = "PLACEHOLDER" },
        { name = "TTYD_TOKEN", value = "PLACEHOLDER" }
      ]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.flav_terminal_logs.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "terminal"
        }
      }
    },
    {
      name = "tunnel"
      image     = "cloudflare/cloudflared:latest"
      command = ["tunnel", "--url", "http://localhost:7681"]
      essential = true
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.flav_terminal_logs.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "tunnel"
        }
      }
    }
  ])
}

resource "aws_security_group" "fargate_sg" {
  name        = "flav-fargate-sg"
  description = "Security group for FLAV Fargate Terminal"
  vpc_id      = var.vpc_id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

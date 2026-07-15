resource "aws_iam_role" "flav_lambda_role" {
  name = "flav_lambda_execution_role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      }
    ]
  })

}

resource "aws_iam_role_policy" "flav_lambda_data_policy" {
  name = "flav_lambda_data_access"
  role = aws_iam_role.flav_lambda_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "dynamodb:PutItem",
          "dynamodb:GetItem",
          "dynamodb:UpdateItem",
          "dynamodb:DeleteItem",
          "dynamodb:Scan",
          "dynamodb:Query",
          "dynamodb:BatchWriteItem"
        ]
        Resource = [
          aws_dynamodb_table.flav_personas.arn,
          aws_dynamodb_table.flav_conversations.arn,
          aws_dynamodb_table.flav_metrics.arn,
          aws_dynamodb_table.flav_trait_pool.arn,
          aws_dynamodb_table.flav_persona_traits.arn,
          aws_dynamodb_table.flav_trait_influence.arn,
          aws_dynamodb_table.flav_query_patterns.arn,
          aws_dynamodb_table.flav_pool_candidates.arn,
          "${aws_dynamodb_table.flav_conversations.arn}/index/*",
          "${aws_dynamodb_table.flav_metrics.arn}/index/*",
          "${aws_dynamodb_table.flav_query_patterns.arn}/index/*",
          "${aws_dynamodb_table.flav_trait_pool.arn}/index/PoolStatusIndex"
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "s3:PutObject",
          "s3:DeleteObject",
          "s3:GetObject",
          "s3:ListBucket",
        ]
        Resource = [
          aws_s3_bucket.flav_assets.arn,
          "${aws_s3_bucket.flav_assets.arn}/*"
        ]
      },
      {
        Effect = "Allow"
        Action = [
            "logs:CreateLogGroup",
            "logs:CreateLogStream",
            "logs:PutLogEvents"
        ]
        Resource = "arn:aws:logs:*:*:*"
      }
    ]
  })

}


resource "aws_iam_policy" "lambda_ecs_trigger_policy"{
  name = "lambda_ecs_trigger_policy"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = ["ecs:RunTask", "iam:PassRole"],
      Effect = "Allow",
      Resource = "*" 
    }]
  })
}

resource "aws_iam_role_policy_attachment" "attach_ecs_trigger" {
  role       = aws_iam_role.flav_lambda_role.name
  policy_arn = aws_iam_policy.lambda_ecs_trigger_policy.arn
}

resource "aws_iam_policy" "session_manager_policy"{
  name = "flav_session_manager_policy"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = ["ecs:RunTask", "ecs:DescribeTasks"],
        Effect = "Allow",
        Resource = "*" 
      },
      {
        Action = "iam:PassRole",
        Effect = "Allow",
        Resource = "*"
      },
      {
        Action = ["ec2:DescribeSubnets", "ec2:DescribeSecurityGroups"],
        Effect = "Allow",
        Resource = "*"
      },
      {
        Action = ["logs:GetLogEvents", "logs:DescribeLogStreams"],
        Effect = "Allow",
        Resource = "arn:aws:logs:*:*:log-group:/ecs/flav-terminal:*"
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "attach_session_mgr"{
  role       = aws_iam_role.flav_lambda_role.name
  policy_arn = aws_iam_policy.session_manager_policy.arn
}
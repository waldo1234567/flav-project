data "archive_file" "trigger_eval_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/trigger_eval"
  output_path = "${path.module}/.terraform/archives/trigger_eval.zip"
}

data "archive_file" "eval_agent_1_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/eval_agent_1"
  output_path = "${path.module}/.terraform/archives/eval_agent_1.zip"
}

data "archive_file" "eval_agent_2_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/eval_agent_2"
  output_path = "${path.module}/.terraform/archives/eval_agent_2.zip"
}

data "archive_file" "eval_agent_3_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/eval_agent_3"
  output_path = "${path.module}/.terraform/archives/eval_agent_3.zip"
}

data "archive_file" "eval_agent_5_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/eval_agent_5"
  output_path = "${path.module}/.terraform/archives/eval_agent_5.zip"
}


resource "aws_lambda_function" "flav_eval_agent_1" {
  function_name    = "flav-eval-agent-1"
  role             = aws_iam_role.flav_lambda_role.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.eval_agent_1_zip.output_path
  source_code_hash = data.archive_file.eval_agent_1_zip.output_base64sha256
  timeout          = 30

  environment {
    variables = {
      METRICS_TABLE = aws_dynamodb_table.flav_metrics.name
    }
  }
}

resource "aws_lambda_function" "flav_eval_agent_2" {
  function_name    = "flav-eval-agent-2"
  role             = aws_iam_role.flav_lambda_role.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.eval_agent_2_zip.output_path
  source_code_hash = data.archive_file.eval_agent_2_zip.output_base64sha256
  timeout          = 30

  environment {
    variables = {
      CONVERSATIONS_TABLE = aws_dynamodb_table.flav_conversations.name
      GEMINI_SECRET_ARN   = aws_secretsmanager_secret.flav_llm_keys.arn
      PERSONAS_TABLE      = aws_dynamodb_table.flav_personas.name
    }
  }
}

resource "aws_lambda_function" "flav_eval_agent_3" {
  function_name    = "flav-eval-agent-3"
  role             = aws_iam_role.flav_lambda_role.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.eval_agent_3_zip.output_path
  source_code_hash = data.archive_file.eval_agent_3_zip.output_base64sha256
  timeout          = 30

  environment {
    variables = {
      GEMINI_SECRET_ARN = aws_secretsmanager_secret.flav_llm_keys.arn
    }
  }
}

resource "aws_lambda_function" "flav_eval_agent_4" {
  function_name = "flav-eval-agent-4"
  role          = aws_iam_role.flav_lambda_role.arn
  timeout       = 60
  memory_size   = 2048
  package_type  = "Image"
  image_uri     = "${aws_ecr_repository.flav_lambdas.repository_url}:latest"

  image_config {
    command = ["lambdas/eval_agent_4/handler.lambda_handler"]
  }

  environment {
    variables = {
      ASSETS_BUCKET = aws_s3_bucket.flav_assets.bucket
    }
  }

}

resource "aws_lambda_function" "flav_eval_agent_5" {
  function_name = "flav-eval-agent-5"
  role          = aws_iam_role.flav_lambda_role.arn
  timeout       = 550
  memory_size = 3008
  package_type = "Image"
  image_uri = "${aws_ecr_repository.flav_lambdas.repository_url}:latest"

  image_config {
    command = ["lambdas/eval_agent_5/handler.lambda_handler"]
  }

  environment {
    variables = {
      CONVERSATIONS_TABLE   = aws_dynamodb_table.flav_conversations.name
      PERSONA_TRAITS_TABLE  = aws_dynamodb_table.flav_persona_traits.name
      TRAIT_POOL_TABLE      = aws_dynamodb_table.flav_trait_pool.name
      TRAIT_INFLUENCE_TABLE = aws_dynamodb_table.flav_trait_influence.name
      QUERY_PATTERNS_TABLE  = aws_dynamodb_table.flav_query_patterns.name
      POOL_CANDIDATES_TABLE = aws_dynamodb_table.flav_pool_candidates.name
      GEMINI_SECRET_ARN = aws_secretsmanager_secret.flav_llm_keys.arn
      PERSONAS_TABLE =  aws_dynamodb_table.flav_personas.name
    }
  }
}


resource "aws_iam_role" "flav_sfn_role" {
  name = "flav_step_functions_role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole",
      Effect = "Allow",
      Principal = {
        Service = "states.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy" "flav_sfn_policy" {
  name = "flav_sfn_lambda_invoke"
  role = aws_iam_role.flav_sfn_role.id
  policy = jsonencode({
    Version = "2012-10-17",
    Statement = [{
      Effect = "Allow",
      Action = "lambda:InvokeFunction",
      Resource = [
        aws_lambda_function.flav_eval_agent_1.arn, aws_lambda_function.flav_eval_agent_2.arn,
        aws_lambda_function.flav_eval_agent_3.arn, aws_lambda_function.flav_eval_agent_4.arn, aws_lambda_function.flav_eval_agent_5.arn
      ]
    }]
  })
}

resource "aws_sfn_state_machine" "flav_eval_pipeline" {
  name     = "flav-eval-pipeline"
  role_arn = aws_iam_role.flav_sfn_role.arn
  definition = jsonencode({
    Comment = "FLAV Multi-Agent Evaluation Pipeline",
    StartAt = "ParallelEvaluation",
    States = {
      ParallelEvaluation = {
        Type       = "Parallel",
        Next       = "Agent3Synthesis",
        ResultPath = "$.parallel_results",
        Branches = [
          { StartAt = "Agent1Metrics", States = { Agent1Metrics = { Type = "Task", Resource = aws_lambda_function.flav_eval_agent_1.arn, End = true } } },
          { StartAt = "Agent2Quality", States = { Agent2Quality = { Type = "Task", Resource = aws_lambda_function.flav_eval_agent_2.arn, End = true } } }
        ]
      },
      Agent3Synthesis      = { Type = "Task", Resource = aws_lambda_function.flav_eval_agent_3.arn, Next = "Agent4MemoryEmbed" },
      Agent4MemoryEmbed    = { Type = "Task", Resource = aws_lambda_function.flav_eval_agent_4.arn, Next = "Agent5TraitEvolution" },
      Agent5TraitEvolution = { Type = "Task", Resource = aws_lambda_function.flav_eval_agent_5.arn, End = true }
    }
  })
}

resource "aws_lambda_function" "flav_trigger_eval" {
  function_name    = "flav-trigger-eval"
  role             = aws_iam_role.flav_lambda_role.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.trigger_eval_zip.output_path
  source_code_hash = data.archive_file.trigger_eval_zip.output_base64sha256
  environment {
    variables = {
      STATE_MACHINE_ARN = aws_sfn_state_machine.flav_eval_pipeline.arn
    }
  }
}

resource "aws_iam_role_policy" "flav_lambda_sfn_trigger" {
  name = "flav_lambda_sfn_trigger"
  role = aws_iam_role.flav_lambda_role.id
  policy = jsonencode({
    Version = "2012-10-17",
    Statement = [{
      Effect   = "Allow",
      Action   = "states:StartExecution",
      Resource = aws_sfn_state_machine.flav_eval_pipeline.arn
    }]
  })
}


resource "aws_apigatewayv2_integration" "trigger_integration" {
  api_id           = aws_apigatewayv2_api.flav_api.id
  integration_type = "AWS_PROXY"
  integration_uri  = aws_lambda_function.flav_trigger_eval.invoke_arn
}

resource "aws_apigatewayv2_route" "post_eval" {
  api_id    = aws_apigatewayv2_api.flav_api.id
  route_key = "POST /personas/{persona_id}/eval"
  target    = "integrations/${aws_apigatewayv2_integration.trigger_integration.id}"
}

resource "aws_lambda_permission" "api_gw_eval" {
  statement_id  = "AllowAPIGW"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.flav_trigger_eval.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.flav_api.execution_arn}/*/*"
}

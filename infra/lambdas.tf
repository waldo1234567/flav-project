data "archive_file" "create_personas_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/create_personas"
  output_path = "${path.module}/.terraform/archives/create_personas.zip"
}

resource "aws_sqs_queue" "flav_memory_queue" {
  name                        = "flav-memory-queue.fifo"
  fifo_queue                  = true
  content_based_deduplication = true
  visibility_timeout_seconds  = 120
}

resource "aws_sqs_queue" "flav_cleanup_queue" {
  name                       = "flav-cleanup-queue"
  visibility_timeout_seconds = 300
}

resource "aws_sqs_queue" "flav_influence_queue" {
  name                        = "flav-influence-queue.fifo"
  fifo_queue                  = true
  content_based_deduplication = true
  visibility_timeout_seconds  = 120
}

resource "aws_iam_role_policy" "flav_sqs_policy" {
  name = "flav_lambda_sqs_access"
  role = aws_iam_role.flav_lambda_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "sqs:SendMessage",
          "sqs:ReceiveMessage",
          "sqs:DeleteMessage",
          "sqs:GetQueueAttributes"
        ]
        Resource = [
          aws_sqs_queue.flav_memory_queue.arn,
          aws_sqs_queue.flav_influence_queue.arn
        ]
      }
    ]
  })
}

resource "aws_iam_role_policy" "flav_sqs_cleanup_policy" {
  name = "flav_lambda_cleanup_sqs_access"
  role = aws_iam_role.flav_lambda_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "sqs:SendMessage",
          "sqs:ReceiveMessage",
          "sqs:DeleteMessage",
          "sqs:GetQueueAttributes"
        ]
        Resource = aws_sqs_queue.flav_cleanup_queue.arn
      }
    ]
  })
}

data "archive_file" "cleanup_worker_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/cleanup_worker"
  output_path = "${path.module}/.terraform/archives/cleanup_worker.zip"
}


resource "aws_lambda_function" "flav_cleanup_worker" {
  function_name    = "flav-cleanup-worker"
  role             = aws_iam_role.flav_lambda_role.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  timeout          = 300
  filename         = data.archive_file.cleanup_worker_zip.output_path
  source_code_hash = data.archive_file.cleanup_worker_zip.output_base64sha256

  environment {
    variables = {
      CONVERSATIONS_TABLE = aws_dynamodb_table.flav_conversations.name
      METRICS_TABLE       = aws_dynamodb_table.flav_metrics.name
    }
  }
}

resource "aws_lambda_event_source_mapping" "cleanup_sqs_trigger" {
  event_source_arn = aws_sqs_queue.flav_cleanup_queue.arn
  function_name    = aws_lambda_function.flav_cleanup_worker.arn
  batch_size       = 10
}

data "archive_file" "memory_updater_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/memory_updater"
  output_path = "${path.module}/.terraform/archives/memory_updater.zip"
}

resource "aws_s3_object" "memory_updater_s3_zip" {
  bucket = aws_s3_bucket.flav_assets.bucket
  key    = "deployments/memory_updater_${data.archive_file.memory_updater_zip.output_md5}.zip"
  source = data.archive_file.memory_updater_zip.output_path
}

resource "aws_lambda_function" "flav_memory_updater" {
  function_name = "flav-memory-updater"
  role          = aws_iam_role.flav_lambda_role.arn
  timeout       = 90
  memory_size   = 2048
  package_type  = "Image"
  image_uri     = "${aws_ecr_repository.flav_lambdas.repository_url}:latest"

  image_config {
    command = ["lambdas/memory_updater/handler.lambda_handler"]
  }
  environment {
    variables = {
      ASSETS_BUCKET     = aws_s3_bucket.flav_assets.bucket
      GEMINI_SECRET_ARN = aws_secretsmanager_secret.flav_llm_keys.arn
    }
  }
}

resource "aws_lambda_event_source_mapping" "sqs_trigger" {
  event_source_arn = aws_sqs_queue.flav_memory_queue.arn
  function_name    = aws_lambda_function.flav_memory_updater.arn
  batch_size       = 1
}

resource "aws_lambda_function" "flav_create_persona" {
  function_name    = "flav-create-persona"
  role             = aws_iam_role.flav_lambda_role.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.create_personas_zip.output_path
  source_code_hash = data.archive_file.create_personas_zip.output_base64sha256
  timeout          = 10

  environment {
    variables = {
      PERSONAS_TABLE       = aws_dynamodb_table.flav_personas.name
      TRAIT_POOL_TABLE     = aws_dynamodb_table.flav_trait_pool.name
      PERSONA_TRAITS_TABLE = aws_dynamodb_table.flav_persona_traits.name
      GEMINI_SECRET_ARN    = aws_secretsmanager_secret.flav_llm_keys.arn
    }
  }
}


data "archive_file" "chat_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/chat"
  output_path = "${path.module}/.terraform/archives/chat.zip"
}

resource "aws_s3_object" "chat_s3_zip" {
  bucket = aws_s3_bucket.flav_assets.bucket
  key    = "deployments/chat_${data.archive_file.chat_zip.output_md5}.zip"
  source = data.archive_file.chat_zip.output_path
}

resource "aws_lambda_function" "flav_chat" {
  function_name = "flav-chat"
  role          = aws_iam_role.flav_lambda_role.arn
  timeout       = 90
  memory_size   = 2048

  package_type = "Image"
  image_uri    = "${aws_ecr_repository.flav_lambdas.repository_url}:latest"

  image_config {
    command = ["lambdas/chat/handler.lambda_handler"]
  }

  environment {
    variables = {
      PERSONAS_TABLE       = aws_dynamodb_table.flav_personas.name
      CONVERSATIONS_TABLE  = aws_dynamodb_table.flav_conversations.name
      METRICS_TABLE        = aws_dynamodb_table.flav_metrics.name
      ASSETS_BUCKET        = aws_s3_bucket.flav_assets.bucket
      GEMINI_SECRET_ARN    = aws_secretsmanager_secret.flav_llm_keys.arn
      MEMORY_QUEUE_URL     = aws_sqs_queue.flav_memory_queue.url
      TRAIT_POOL_TABLE     = aws_dynamodb_table.flav_trait_pool.name
      PERSONA_TRAITS_TABLE = aws_dynamodb_table.flav_persona_traits.name
      INFLUENCE_QUEUE_URL  = aws_sqs_queue.flav_influence_queue.url
      PERSONA_TRAITS_TABLE = aws_dynamodb_table.flav_persona_traits.name
    }
  }
}


data "archive_file" "get_persona_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/get_persona"
  output_path = "${path.module}/.terraform/archives/get_persona.zip"
}

data "archive_file" "list_personas_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/list_personas"
  output_path = "${path.module}/.terraform/archives/list_personas.zip"
}

data "archive_file" "delete_persona_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/delete_persona"
  output_path = "${path.module}/.terraform/archives/delete_persona.zip"
}

data "archive_file" "history_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/history"
  output_path = "${path.module}/.terraform/archives/history.zip"
}

data "archive_file" "pool_manager_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/pool_manager"
  output_path = "${path.module}/.terraform/archives/pool_manager.zip"
}

data "archive_file" "research_export_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/research_export"
  output_path = "${path.module}/.terraform/archives/research_export.zip"
}

data "archive_file" "fuse_personas_zip" {
  type        = "zip"
  source_dir  = "${path.module}/lambdas/fuse_personas"
  output_path = "${path.module}/.terraform/archives/fuse_personas.zip"
}

resource "aws_lambda_function" "flav_get_persona" {
  function_name    = "flav-get-persona"
  role             = aws_iam_role.flav_lambda_role.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.get_persona_zip.output_path
  source_code_hash = data.archive_file.get_persona_zip.output_base64sha256
  timeout          = 10

  environment {
    variables = {
      PERSONAS_TABLE = aws_dynamodb_table.flav_personas.name
    }
  }
}

resource "aws_lambda_function" "flav_list_personas" {
  function_name    = "flav-list-personas"
  role             = aws_iam_role.flav_lambda_role.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.list_personas_zip.output_path
  source_code_hash = data.archive_file.list_personas_zip.output_base64sha256
  timeout          = 10

  environment {
    variables = {
      PERSONAS_TABLE = aws_dynamodb_table.flav_personas.name
    }
  }
}

resource "aws_lambda_function" "flav_delete_persona" {
  function_name    = "flav-delete-persona"
  role             = aws_iam_role.flav_lambda_role.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.delete_persona_zip.output_path
  source_code_hash = data.archive_file.delete_persona_zip.output_base64sha256
  timeout          = 15

  environment {
    variables = {
      PERSONAS_TABLE    = aws_dynamodb_table.flav_personas.name
      CLEANUP_QUEUE_URL = aws_sqs_queue.flav_cleanup_queue.url
      ASSETS_BUCKET     = aws_s3_bucket.flav_assets.bucket
    }
  }
}

resource "aws_lambda_function" "flav_history" {
  function_name    = "flav-history"
  role             = aws_iam_role.flav_lambda_role.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.history_zip.output_path
  source_code_hash = data.archive_file.history_zip.output_base64sha256
  timeout          = 10

  environment {
    variables = {
      CONVERSATIONS_TABLE = aws_dynamodb_table.flav_conversations.name
    }
  }
}


resource "aws_lambda_function" "flav_pool_manager" {
  function_name    = "flav-pool-manager"
  role             = aws_iam_role.flav_lambda_role.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.pool_manager_zip.output_path
  source_code_hash = data.archive_file.pool_manager_zip.output_base64sha256
  timeout          = 15

  environment {
    variables = {
      TRAIT_POOL_TABLE = aws_dynamodb_table.flav_trait_pool.name
    }
  }
}


resource "aws_lambda_function" "flav_influence_analyzer" {
  function_name = "flav-influence-analyzer"
  role          = aws_iam_role.flav_lambda_role.arn
  timeout       = 120
  memory_size   = 2048
  package_type  = "Image"
  image_uri     = "${aws_ecr_repository.flav_lambdas.repository_url}:latest"

  image_config {
    command = ["lambdas/influence_analyzer/handler.lambda_handler"]
  }

  environment {
    variables = {
      PERSONA_TRAITS_TABLE  = aws_dynamodb_table.flav_persona_traits.name
      TRAIT_POOL_TABLE      = aws_dynamodb_table.flav_trait_pool.name
      TRAIT_INFLUENCE_TABLE = aws_dynamodb_table.flav_trait_influence.name
    }
  }
}


resource "aws_lambda_event_source_mapping" "flav_influence_trigger" {
  event_source_arn = aws_sqs_queue.flav_influence_queue.arn
  function_name    = aws_lambda_function.flav_influence_analyzer.arn
  batch_size       = 5
}

resource "aws_lambda_function" "flav_research_export" {
  function_name = "flav-research-export"
  role          = aws_iam_role.flav_lambda_role.arn
  timeout       = 60
  memory_size   = 2048
  package_type  = "Image"
  image_uri     = "${aws_ecr_repository.flav_lambdas.repository_url}:latest"

  image_config {
    command = ["lambdas/research_export/handler.lambda_handler"]
  }

  environment {
    variables = {
      ASSETS_BUCKET         = aws_s3_bucket.flav_assets.bucket
      CONVERSATIONS_TABLE   = aws_dynamodb_table.flav_conversations.name
      PERSONAS_TABLE        = aws_dynamodb_table.flav_personas.name
      PERSONA_TRAITS_TABLE  = aws_dynamodb_table.flav_persona_traits.name
      TRAIT_INFLUENCE_TABLE = aws_dynamodb_table.flav_trait_influence.name
    }
  }
}

resource "aws_lambda_function" "flav_fuse_personas" {
  function_name = "flav-fuse-personas"
  role          = aws_iam_role.flav_lambda_role.arn
  package_type  = "Image"
  image_uri     = "${aws_ecr_repository.flav_lambdas.repository_url}:latest"
  timeout       = 15
  memory_size   = 256

  image_config {
    command = ["lambdas.fuse_personas.handler.lambda_handler"]
  }

  environment {
    variables = {
      PERSONAS_TABLE       = aws_dynamodb_table.flav_personas.name
      PERSONA_TRAITS_TABLE = aws_dynamodb_table.flav_persona_traits.name
      TRAIT_POOL_TABLE     = aws_dynamodb_table.flav_trait_pool.name
      GEMINI_SECRET_ARN    = aws_secretsmanager_secret.flav_llm_keys.arn
    }
  }
}

resource "aws_lambda_function" "flav_session_manager" {
  function_name = "flav-session-manager"
  role = aws_iam_role.flav_lambda_role.arn
  package_type = "Image"
  image_uri  ="${aws_ecr_repository.flav_lambdas.repository_url}:latest"
  timeout = 45

  image_config {
    command = ["lambdas.session_manager.handler.lambda_handler"]
  }

  environment {
    variables = {
      FLAV_API_URL = aws_apigatewayv2_api.flav_api.api_endpoint
    }
  }
}


resource "aws_lambda_function" "flav_persona_metrics" {
  function_name = "flav-persona-metrics"
  role = aws_iam_role.flav_lambda_role.arn
  package_type = "Image"
  image_uri = "${aws_ecr_repository.flav_lambdas.repository_url}:latest"
  image_config {
    command = ["lambdas.persona_metrics.handler.lambda_handler"]
  }

  environment {
    variables = {
      PERSONAS_TABLE       = aws_dynamodb_table.flav_personas.name
      PERSONA_TRAITS_TABLE = aws_dynamodb_table.flav_persona_traits.name
    }
  }
}

resource "aws_lambda_function" "flav_pool_list" {
  function_name = "flav-pool-list"
  role = aws_iam_role.flav_lambda_role.arn
  package_type = "Image"
  image_uri = "${aws_ecr_repository.flav_lambdas.repository_url}:latest"
  image_config {
    command = ["lambdas.pool_list.handler.lambda_handler"]
  }

  environment {
    variables = {
      TRAIT_POOL_TABLE = aws_dynamodb_table.flav_trait_pool.name
    }
  }

}
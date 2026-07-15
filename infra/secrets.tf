resource "aws_secretsmanager_secret" "flav_llm_keys" {
  name        = "flav/llm/gemini-api-key"
  description = "API key for Gemini LLM Orches"
}

resource "aws_iam_role_policy" "flav_lambdas_secrets_policy" {
  name = "flav_lambda_secrets_access"
  role = aws_iam_role.flav_lambda_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
        {
            Effect = "Allow"
            Action = [
                "secretsmanager:GetSecretValue"
            ]
            Resource = aws_secretsmanager_secret.flav_llm_keys.arn
        }
    ]
  })
}

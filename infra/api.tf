resource "aws_apigatewayv2_api" "flav_api" {
  name          = "flav-http-api"
  protocol_type = "HTTP"
}

resource "aws_apigatewayv2_stage" "flav_api_default_stage" {
  api_id      = aws_apigatewayv2_api.flav_api.id
  name        = "$default"
  auto_deploy = true
}

resource "aws_apigatewayv2_integration" "create_persona_integration" {
  api_id           = aws_apigatewayv2_api.flav_api.id
  integration_type = "AWS_PROXY"
  integration_uri  = aws_lambda_function.flav_create_persona.invoke_arn
}

resource "aws_apigatewayv2_integration" "chat_integration" {
  api_id           = aws_apigatewayv2_api.flav_api.id
  integration_type = "AWS_PROXY"
  integration_uri  = aws_lambda_function.flav_chat.invoke_arn
}

resource "aws_apigatewayv2_integration" "get_persona_integration" {
  api_id           = aws_apigatewayv2_api.flav_api.id
  integration_type = "AWS_PROXY"
  integration_uri  = aws_lambda_function.flav_get_persona.invoke_arn
}

resource "aws_apigatewayv2_integration" "list_personas_integration" {
  api_id           = aws_apigatewayv2_api.flav_api.id
  integration_type = "AWS_PROXY"
  integration_uri  = aws_lambda_function.flav_list_personas.invoke_arn
}

resource "aws_apigatewayv2_integration" "delete_persona_integration" {
  api_id           = aws_apigatewayv2_api.flav_api.id
  integration_type = "AWS_PROXY"
  integration_uri  = aws_lambda_function.flav_delete_persona.invoke_arn
}

resource "aws_apigatewayv2_integration" "history_integration" {
  api_id           = aws_apigatewayv2_api.flav_api.id
  integration_type = "AWS_PROXY"
  integration_uri  = aws_lambda_function.flav_history.invoke_arn
}

resource "aws_apigatewayv2_integration" "research_export_integration" {
  api_id           = aws_apigatewayv2_api.flav_api.id
  integration_type = "AWS_PROXY"
  integration_uri  = aws_lambda_function.flav_research_export.invoke_arn
}

resource "aws_apigatewayv2_integration" "fuse_personas_integration" {
  api_id = aws_apigatewayv2_api.flav_api.id
  integration_type = "AWS_PROXY"
  integration_uri = aws_lambda_function.flav_fuse_personas.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_integration" "metrics_integration" {
  api_id           = aws_apigatewayv2_api.flav_api.id
  integration_type = "AWS_PROXY"
  integration_uri  = aws_lambda_function.flav_persona_metrics.invoke_arn
}


resource "aws_apigatewayv2_integration" "pool_list_integration" {
  api_id           = aws_apigatewayv2_api.flav_api.id
  integration_type = "AWS_PROXY"
  integration_uri  = aws_lambda_function.flav_pool_list.invoke_arn
}

resource "aws_apigatewayv2_integration" "session_integration" {
  api_id = aws_apigatewayv2_api.flav_api.id
  integration_type = "AWS_PROXY"
  integration_uri = aws_lambda_function.flav_session_manager.invoke_arn
  payload_format_version = "2.0"
}


resource "aws_apigatewayv2_route" "create_persona_route" {
  api_id    = aws_apigatewayv2_api.flav_api.id
  route_key = "POST /personas"
  target    = "integrations/${aws_apigatewayv2_integration.create_persona_integration.id}"
}

resource "aws_apigatewayv2_route" "chat_route" {
  api_id    = aws_apigatewayv2_api.flav_api.id
  route_key = "POST /chat"
  target    = "integrations/${aws_apigatewayv2_integration.chat_integration.id}"
}

resource "aws_apigatewayv2_route" "get_persona_route" {
  api_id    = aws_apigatewayv2_api.flav_api.id
  route_key = "GET /personas/{persona_id}"
  target    = "integrations/${aws_apigatewayv2_integration.get_persona_integration.id}"
}

resource "aws_apigatewayv2_route" "list_personas_route" {
  api_id    = aws_apigatewayv2_api.flav_api.id
  route_key = "GET /personas"
  target    = "integrations/${aws_apigatewayv2_integration.list_personas_integration.id}"
}

resource "aws_apigatewayv2_route" "delete_persona_route" {
  api_id    = aws_apigatewayv2_api.flav_api.id
  route_key = "DELETE /personas/{persona_id}"
  target    = "integrations/${aws_apigatewayv2_integration.delete_persona_integration.id}"
}

resource "aws_apigatewayv2_route" "history_route" {
  api_id    = aws_apigatewayv2_api.flav_api.id
  route_key = "POST /history"
  target    = "integrations/${aws_apigatewayv2_integration.history_integration.id}"
}

resource "aws_apigatewayv2_route" "research_export_route" {
  api_id    = aws_apigatewayv2_api.flav_api.id
  route_key = "POST /research/export"
  target    = "integrations/${aws_apigatewayv2_integration.research_export_integration.id}"
}

resource "aws_apigatewayv2_route" "fuse_personas_route" {
  api_id    = aws_apigatewayv2_api.flav_api.id
  route_key = "POST /personas/fuse"
  target = "integrations/${aws_apigatewayv2_integration.fuse_personas_integration.id}"  
}

resource "aws_apigatewayv2_route" "session_route" {
  api_id = aws_apigatewayv2_api.flav_api.id
  route_key = "POST /sessions"
  target = "integrations/${aws_apigatewayv2_integration.session_integration.id}"
}

resource "aws_apigatewayv2_route" "metrics_route" {
  api_id    = aws_apigatewayv2_api.flav_api.id
  route_key = "GET /personas/{persona_id}/metrics"
  target    = "integrations/${aws_apigatewayv2_integration.metrics_integration.id}"
}

resource "aws_apigatewayv2_route" "pool_route" {
  api_id    = aws_apigatewayv2_api.flav_api.id
  route_key = "GET /pool"
  target    = "integrations/${aws_apigatewayv2_integration.pool_list_integration.id}"
}

resource "aws_apigatewayv2_route" "session_get_route" {
  api_id    = aws_apigatewayv2_api.flav_api.id
  route_key = "GET /sessions"
  target    = "integrations/${aws_apigatewayv2_integration.session_integration.id}"
}

resource "aws_lambda_permission" "api_gw_invoke_create_persona" {
  statement_id  = "AllowExecutionFromAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.flav_create_persona.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.flav_api.execution_arn}/*/*"
}

resource "aws_lambda_permission" "api_gw_invoke_chat" {
  statement_id  = "AllowExecutionFromAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.flav_chat.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.flav_api.execution_arn}/*/*"
}

resource "aws_lambda_permission" "api_gw_invoke_get_persona" {
  statement_id  = "AllowExecutionFromAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.flav_get_persona.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.flav_api.execution_arn}/*/*"
}

resource "aws_lambda_permission" "api_gw_invoke_list_personas" {
  statement_id  = "AllowExecutionFromAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.flav_list_personas.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.flav_api.execution_arn}/*/*"
}

resource "aws_lambda_permission" "api_gw_invoke_delete_persona" {
  statement_id  = "AllowExecutionFromAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.flav_delete_persona.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.flav_api.execution_arn}/*/*"
}

resource "aws_lambda_permission" "api_gw_history" {
  statement_id  = "AllowExecutionFromAPIGatewayHistory"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.flav_history.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.flav_api.execution_arn}/*/*"
}

resource "aws_lambda_permission" "api_gw_research_export_permission" {
  statement_id  = "AllowExecutionFromAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.flav_research_export.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.flav_api.execution_arn}/*/*/research/export"
}

resource "aws_lambda_permission" "api_gw_fuse_personas" {
  statement_id = "AllowExecutionFromAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.flav_fuse_personas.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.flav_api.execution_arn}/*/*"  
}

resource "aws_lambda_permission" "api_gw_metrics_persona" {
  statement_id = "AllowExecutionFromAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.flav_persona_metrics.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.flav_api.execution_arn}/*/*"  
}

resource "aws_lambda_permission" "api_gw_pool_list" {
  statement_id = "AllowExecutionFromAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.flav_pool_list.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.flav_api.execution_arn}/*/*"  
}


resource "aws_lambda_permission" "api_gw_sessions" {
  statement_id  = "AllowExecutionFromAPIGatewaySessions"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.flav_session_manager.function_name
  principal = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.flav_api.execution_arn}/*/*"
}

output "api_endpoint" {
  description = "The base URL for the FLAV API"
  value       = aws_apigatewayv2_api.flav_api.api_endpoint
}

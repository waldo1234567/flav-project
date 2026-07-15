resource "aws_cloudwatch_dashboard" "flav_dashboard" {
  dashboard_name = "FLAV-core-observability"

  dashboard_body = jsonencode({
    widgets = [
      {
        type   = "metric"
        x      = 0
        y      = 0
        width  = 12
        height = 6
        properties = {
          metrics = [
            ["AWS/Lambda", "Invocations", "FunctionName", aws_lambda_function.flav_chat.function_name, { "stat" : "Sum", "color" : "#2ca02c" }],
            [".", "Errors", ".", ".", { "stat" : "Sum", "color" : "#d62728" }]
          ]
          view    = "timeSeries"
          stacked = false
          region  = "ap-northeast-1"
          title   = "Chat Endpoint: Invocations & Errors"
          period  = 300
        }
      },
      {
        type   = "metric"
        x      = 12
        y      = 0
        width  = 12
        height = 6
        properties = {
          metrics = [
            ["AWS/Lambda", "Duration", "FunctionName", aws_lambda_function.flav_chat.function_name, { "stat" : "Average" }],
            [".", ".", ".", ".", { "stat" : "p95" }],
            [".", ".", ".", ".", { "stat" : "Maximum" }]
          ]
          view    = "timeSeries"
          stacked = false
          region  = "ap-northeast-1"
          title   = "Chat Endpoint: Inference Latency (ms)"
          period  = 300
        }
      },
      {
        type   = "log"
        x      = 0
        y      = 6
        width  = 24
        height = 6
        properties = {
          query   = "SOURCE '/aws/lambda/${aws_lambda_function.flav_chat.function_name}' | fields @timestamp, @message\n| filter @message like /total_tokens/\n| display @timestamp, @message\n| sort @timestamp desc\n| limit 20"
          region  = "ap-northeast-1"
          stacked = false
          title   = "Recent LLM Inferences (Log Stream)"
          view    = "table"
        }
      }
    ]
  })
}

resource "aws_sns_topic" "flav_alerts" {
  name = "flav-system-alerts"
}

resource "aws_cloudwatch_metric_alarm" "flav_high_error_rate" {
  alarm_name = "flav-high-error-rate"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods = 1
  metric_name = "Errors"
  namespace = "AWS/Lambda"
  period = 300
  statistic = "Sum"
  threshold = 5
  alarm_description = "Triggers if more than 5 Lambda errors occur within 5 minutes."
  alarm_actions = [aws_sns_topic.flav_alerts.arn]

  dimensions = {
    FunctionName = aws_lambda_function.flav_chat.function_name
  }
}

# All application logs end up here. Old logs are deleted after 7 days.
resource "aws_cloudwatch_log_group" "app" {
  name              = "/payment-switching/app"
  retention_in_days = 7
}

# Saved searches, shown in CloudWatch Logs Insights.
resource "aws_cloudwatch_query_definition" "trace_transaction" {
  name            = "${var.project}/Find a transaction by ID"
  log_group_names = [aws_cloudwatch_log_group.app.name]

  query_string = <<-EOT
    fields @timestamp, service, severity, message, status
    | filter transaction_id = "TRX-015"
    | sort @timestamp asc
  EOT
}

resource "aws_cloudwatch_query_definition" "errors" {
  name            = "${var.project}/Errors by reason"
  log_group_names = [aws_cloudwatch_log_group.app.name]

  query_string = <<-EOT
    filter severity = "ERROR"
    | stats count(*) as errors by service, message, reason
    | sort errors desc
  EOT
}

# Count every log line that has severity ERROR.
resource "aws_cloudwatch_log_metric_filter" "errors" {
  name           = "${var.project}-errors"
  log_group_name = aws_cloudwatch_log_group.app.name
  pattern        = "{ $.severity = \"ERROR\" }"

  metric_transformation {
    name      = "ErrorCount"
    namespace = "PaymentSwitching"
    value     = "1"
  }
}

resource "aws_sns_topic" "alerts" {
  name = "${var.project}-alerts"
}

# AWS sends a confirmation email first. Alerts arrive only after it is accepted.
resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

# One error is enough to send an email in this demo. A busy production system
# would use an error percentage instead.
resource "aws_cloudwatch_metric_alarm" "errors" {
  alarm_name          = "${var.project}-errors"
  alarm_description   = "The payment switch logged an error in the last minute."
  namespace           = "PaymentSwitching"
  metric_name         = "ErrorCount"
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = 1
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

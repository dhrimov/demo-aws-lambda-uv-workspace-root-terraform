module "alarm_insights" {
  source  = "moritzzimmer/lambda/aws"
  version = "8.6.0"

  filename         = "alarm_insights.zip"
  function_name    = "alarm-insights"
  handler          = "alarm_insights.main.handler"
  runtime          = "python3.13"
  source_code_hash = filebase64sha256("${path.module}/alarm_insights.zip")

  architectures = ["arm64"]

  environment = {
    variables = {
      POWERTOOLS_SERVICE_NAME = "alarm-insights"
      POWERTOOLS_LOG_LEVEL    = "INFO"
    }
  }
}

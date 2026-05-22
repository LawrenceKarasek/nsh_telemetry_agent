#This version enqueues one default tenant message every 5 minutes.
data "aws_iam_policy_document" "scheduler_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "scheduler" {
  name               = "${local.prefix}-scheduler-role"
  assume_role_policy = data.aws_iam_policy_document.scheduler_assume_role.json
  tags               = local.common_tags
}

resource "aws_iam_policy" "scheduler_sqs" {
  name = "${local.prefix}-scheduler-sqs-policy"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["sqs:SendMessage"]
        Resource = aws_sqs_queue.jobs.arn
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "scheduler_sqs" {
  role       = aws_iam_role.scheduler.name
  policy_arn = aws_iam_policy.scheduler_sqs.arn
}

resource "aws_scheduler_schedule" "telemetry" {
  name                = "${local.prefix}-telemetry"
  group_name          = "default"
  schedule_expression = var.schedule_expression
  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_sqs_queue.jobs.arn
    role_arn = aws_iam_role.scheduler.arn

    input = jsonencode({
      tenant_id  = var.tenant_id
      run_type   = "telemetry_batch"
    })
  }
}
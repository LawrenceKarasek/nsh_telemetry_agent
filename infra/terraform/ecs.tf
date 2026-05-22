container_definitions = jsonencode([
  {
    name      = "worker"
    image     = var.container_image
    essential = true
    command   = ["python", "/app/src/telemetry_worker/sqs_worker.py"]
    stopTimeout = 120

    environment = [
      { name = "AWS_REGION", value = var.aws_region },
      { name = "LOG_LEVEL", value = "INFO" },
      { name = "WORKER_HEALTH_FILE", value = "/tmp/worker_heartbeat" },

      { name = "DDB_CONFIG_TABLE", value = aws_dynamodb_table.ssid_config.name },
      { name = "DDB_LOCATIONS_TABLE", value = aws_dynamodb_table.locations.name },
      { name = "DDB_BATCH_TABLE", value = aws_dynamodb_table.batch_counter.name },
      { name = "DDB_RUNS_TABLE", value = aws_dynamodb_table.telemetry_runs.name },
      { name = "BATCH_COUNTER_KEY", value = "telemetry_batch" },

      { name = "TIMESERIES_BACKEND", value = "timestream" },
      { name = "TIMESTREAM_DATABASE", value = var.create_timestream ? aws_timestreamwrite_database.this[0].database_name : "meraki" },
      { name = "TIMESTREAM_SSID_ERRORS_TABLE", value = "ssid_errors" },
      { name = "TIMESTREAM_SERIAL_STATS_TABLE", value = "serial_connection_stats" },

      { name = "SQS_QUEUE_URL", value = aws_sqs_queue.jobs.url },
      { name = "SQS_VISIBILITY_TIMEOUT", value = "300" },
      { name = "SQS_WAIT_TIME_SECONDS", value = "20" },
      { name = "SQS_VISIBILITY_HEARTBEAT_SECONDS", value = "60" },
      { name = "DEFAULT_WINDOW_MINUTES", value = tostring(var.default_window_minutes) }
    ]

    healthCheck = {
      command = [
        "CMD-SHELL",
        "python -c \"import os,time,sys; p=os.getenv('WORKER_HEALTH_FILE','/tmp/worker_heartbeat'); sys.exit(0 if os.path.exists(p) and time.time()-os.path.getmtime(p) < 180 else 1)\""
      ]
      interval    = 30
      timeout     = 5
      retries     = 3
      startPeriod = 60
    }

    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.worker.name
        awslogs-region        = var.aws_region
        awslogs-stream-prefix = "ecs"
      }
    }
  }
])
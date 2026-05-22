resource "aws_dynamodb_table" "ssid_config" {
  name         = "SSID_Config"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "tenant_id"
  range_key    = "location_ssid_key"

  attribute {
    name = "tenant_id"
    type = "S"
  }

  attribute {
    name = "location_ssid_key"
    type = "S"
  }

  attribute {
    name = "network_id"
    type = "S"
  }

  global_secondary_index {
    name            = "network_id-index"
    hash_key        = "network_id"
    projection_type = "ALL"
  }

  tags = local.common_tags
}

resource "aws_dynamodb_table" "locations" {
  name         = "Locations"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "tenant_id"
  range_key    = "location_key"

  attribute {
    name = "tenant_id"
    type = "S"
  }

  attribute {
    name = "location_key"
    type = "S"
  }

  tags = local.common_tags
}

resource "aws_dynamodb_table" "batch_counter" {
  name         = "BatchCounter"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "counter_name"

  attribute {
    name = "counter_name"
    type = "S"
  }

  tags = local.common_tags
}

resource "aws_dynamodb_table" "telemetry_runs" {
  name         = "TelemetryRuns"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "run_key"

  attribute {
    name = "run_key"
    type = "S"
  }

  tags = local.common_tags
}
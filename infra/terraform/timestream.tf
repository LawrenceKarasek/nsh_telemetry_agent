resource "aws_timestreamwrite_database" "this" {
  count = var.create_timestream ? 1 : 0

  database_name = "meraki"
  tags          = local.common_tags
}

resource "aws_timestreamwrite_table" "ssid_errors" {
  count = var.create_timestream ? 1 : 0

  database_name = aws_timestreamwrite_database.this[0].database_name
  table_name    = "ssid_errors"

  retention_properties {
    memory_store_retention_period_in_hours  = 24
    magnetic_store_retention_period_in_days = 30
  }

  tags = local.common_tags
}

resource "aws_timestreamwrite_table" "serial_connection_stats" {
  count = var.create_timestream ? 1 : 0

  database_name = aws_timestreamwrite_database.this[0].database_name
  table_name    = "serial_connection_stats"

  retention_properties {
    memory_store_retention_period_in_hours  = 24
    magnetic_store_retention_period_in_days = 30
  }

  tags = local.common_tags
}
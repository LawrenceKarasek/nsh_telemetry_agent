output "ecr_repository_url" {
  value = aws_ecr_repository.worker.repository_url
}

output "sqs_queue_url" {
  value = aws_sqs_queue.jobs.url
}

output "ecs_cluster_name" {
  value = aws_ecs_cluster.this.name
}

output "ecs_service_name" {
  value = aws_ecs_service.worker.name
}
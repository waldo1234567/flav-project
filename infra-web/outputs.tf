output "ecr_repository_url" {
  description = "The URL of the ECR repository to push the terminal image."
  value       = aws_ecr_repository.flav_terminal.repository_url
}
resource "aws_ecr_repository" "flav_lambdas" {
  name = "flav-lambdas"
  image_tag_mutability = "MUTABLE"
  force_delete = true
}

output "ecr_repository_url" {
  value = aws_ecr_repository.flav_lambdas.repository_url
}
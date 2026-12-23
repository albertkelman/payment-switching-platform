output "instance_id" {
  description = "Server ID"
  value       = aws_instance.server.id
}

output "connect_command" {
  description = "Log in to the server with Session Manager"
  value       = "aws ssm start-session --target ${aws_instance.server.id} --region ${var.region}"
}

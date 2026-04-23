output "deployment_mode" {
  description = "Active deployment mode for the private node"
  value       = local.deployment_mode
}

output "bastion_public_ip" {
  value = aws_instance.bastion.public_ip
}

output "alb_dns_name" {
  description = "DNS name of the ALB used to reach the node"
  value       = aws_lb.ai_alb.dns_name
}

output "endpoint_url" {
  description = "Primary endpoint for the selected deployment mode"
  value       = "http://${aws_lb.ai_alb.dns_name}${local.endpoint_path}"
}

output "health_url" {
  description = "Health check endpoint exposed through the ALB"
  value       = "http://${aws_lb.ai_alb.dns_name}/health"
}

output "metrics_url" {
  description = "CPU benchmark metrics endpoint. Null in gpu mode."
  value       = local.is_cpu_mode ? "http://${aws_lb.ai_alb.dns_name}/metrics" : null
}

output "example_url" {
  description = "CPU sample payload endpoint. Null in gpu mode."
  value       = local.is_cpu_mode ? "http://${aws_lb.ai_alb.dns_name}/example" : null
}

output "inference_private_ip" {
  description = "Private IP of the inference or benchmark node"
  value       = aws_instance.gpu_node.private_ip
}

output "gpu_private_ip" {
  description = "Backward-compatible alias for the node private IP"
  value       = aws_instance.gpu_node.private_ip
}

output "repository_url" {
  value = module.service.repository_url
}
output "instance_id" {
  value = module.service.instance_id
}
output "log_group" {
  value = module.service.log_group
}

output "vpc_id" { value = module.network.vpc_id }
output "subnet_id" { value = module.network.subnet_id }
output "security_group_id" { value = module.network.security_group_id }

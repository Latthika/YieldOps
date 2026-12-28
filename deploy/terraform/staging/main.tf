module "network" {
  source            = "../modules/network"
  name              = "${var.name}-staging"
  availability_zone = var.availability_zone
}

module "service" {
  source                = "../modules/service"
  name                  = "${var.name}-staging"
  region                = var.region
  role_arn              = var.role_arn
  instance_profile_name = var.instance_profile_name
  ami_id                = data.aws_ami.approved.id
  instance_type         = var.instance_type
  secret_parameter_name = var.secret_parameter_name
  image_digest          = var.image_digest
  deployment_id         = var.deployment_id
  security_group_id     = module.network.security_group_id
  subnet_id             = module.network.subnet_id
  vpc_id                = module.network.vpc_id
}

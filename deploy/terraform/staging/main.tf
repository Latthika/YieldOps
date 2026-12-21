module "network" {
  source = "../modules/network"
  name   = "${var.name}-staging"
}

module "service" {
  source                = "../modules/service"
  name                  = "${var.name}-staging"
  region                = var.region
  ami_id                = var.ami_id
  instance_type         = var.instance_type
  secret_parameter_name = var.secret_parameter_name
  image_digest          = var.image_digest
  subnet_id             = module.network.subnet_id
  vpc_id                = module.network.vpc_id
}

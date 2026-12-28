# AWS staging validation

On December 28, 2026, YieldOps completed a short-lived, single-server staging test in `us-east-1`. The deployment ran the frozen v0.4 application with the Terraform subnet Availability Zone and `volume_tags` changes included in this release. The validated zone was `us-east-1d`. This release exposes it as a configurable staging default.

## What passed

- The approved immutable image was delivered through ECR and ran on a Linux `t3.small` with IMDSv2, two encrypted disks, and zero inbound security-group rules.
- The operator connected over scoped Systems Manager port forwarding. The API returned healthy status, rejected an unauthenticated request, and served one authenticated simulated inference request.
- YieldOps recorded the experiment ID and telemetry, exposed Prometheus metrics, and delivered application logs to CloudWatch. The telemetry record remained available after the operator restarted the service.

## What failed first

Earlier ECR image uploads failed on the home connection. The upload succeeded on a mobile hotspot. The evidence does not establish a specific network failure mechanism. An earlier AWS attempt also encountered a tagged CloudWatch log-group authorization failure. A separate CloudWatch permission test passed after the tagging policy was corrected.

Preflight review found that AWS could choose a subnet zone that does not offer `t3.small`. The operator selected and checked `us-east-1d` before the final launch. No EC2 launch failed because of the zone. During the final campaign, the dry-run helper failed to parse the AWS CLI error prefix. The parser was fixed, and a fresh dry run of the same saved plan passed before apply.

The first two Session Manager attempts were denied. Port forwarding worked after two policy conditions changed together, so the exact cause of the denials remains unconfirmed.

## Teardown and limits

Automatic cleanup failed because the private cleanup helper read the wrong Terraform field for the CloudWatch alarm name. The owner corrected the lookup and completed cleanup manually. Native AWS checks verified that the instance, disks, network interface, ECR image and repository, CloudWatch resources, and network were gone. The tag index temporarily retained records for the deleted instance and disks. The corrected automatic cleanup path has not been retested live. The cleanup helper is private tooling and is not part of this repository.

This test covered one simulated inference request on one short-lived server. It did not test load, GPU execution, rollback, instance failure recovery, or production availability.

# AWS staging foundation

The staging design runs the existing Linux container on one EC2 instance. The API binds to the host loopback address. Authorized operators connect through AWS Systems Manager Session Manager port forwarding. No public API listener, load balancer, NAT gateway, RDS instance or public TLS endpoint is created.

```mermaid
flowchart LR
  O[Authorized operator] -->|IAM + SSM tunnel| S[Systems Manager]
  S --> H[EC2 host, no inbound rules]
  H -->|loopback 8000| C[YieldOps container]
  H -->|pull by digest| E[ECR]
  H -->|decrypt at startup| P[SSM SecureString]
  C --> V[Encrypted EBS SQLite]
  C --> L[CloudWatch Logs]
  H --> A[EC2 status alarm]
```

The host has a public IPv4 address for outbound access to AWS endpoints and package repositories. Its security group permits no inbound traffic. Session Manager uses outbound HTTPS. Egress is broad in this short-lived design. Remote access is encrypted by the SSM tunnel and API calls require a bearer key. A public service would require a separately designed TLS and identity boundary.

The [AWS staging validation report](AWS_STAGING_VALIDATION.md) records the successful deployment and manual teardown, including the automatic cleanup failure and test limits.

## Alternatives

EC2 offers straightforward Docker operation and an attached block volume for the existing SQLite stores. The operator owns patching, bootstrapping, restart and recovery. A single host has no high availability.

ECS Fargate removes host management and restarts failed tasks. Its task-local storage is ephemeral, so durable shared telemetry would require a separate persistence design such as PostgreSQL or EFS with an appropriate application configuration. Private tasks need outbound connectivity via NAT or endpoints; public tasks need public IPv4. A remotely exposed service usually adds an ALB and TLS. For this short, privately accessed staging smoke test, EC2 avoids those fixed services. A Linux x86 Fargate task with 0.5 vCPU and 1 GB costs approximately $0.0247/hour in us-east-1, plus public IPv4 and other service charges. EC2 t3.small costs approximately $0.0208/hour plus its volumes and IPv4. Fargate is a good option when service orchestration and host maintenance become priorities. Lambda would require adapting the long-running ASGI and streaming lifecycle and is outside this foundation.

## Prerequisites

Use a dedicated AWS staging account or approved sandbox, an IAM identity authorized to create the listed resources, AWS CLI v2, the Session Manager plugin, Docker with buildx, Terraform 1.11.4 and Git. Select an approved Amazon Linux 2023 x86_64 AMI with SSM Agent and AWS CLI installed. Confirm region and quotas. The instance needs outbound access to package repositories, ECR, SSM and CloudWatch. An administrator must create and control the fixed staging runtime role, instance profile and permissions boundary. Supply the role ARN and profile name in private variables. The deployment identity must not be able to change them. Configure an existing standard SSM SecureString parameter containing a randomly generated API key of at least 32 bytes. Create it through an approved secure workflow outside Terraform. Do not put its value in tfvars, shell history, state or source control. The example IAM policy supports the AWS-managed SSM key; a customer-managed key also needs an appropriate key policy and scoped decrypt permission.

The staging variable `availability_zone` defaults to `us-east-1d`. Set it in your private tfvars if another zone is appropriate. Availability Zone letters can map to different locations between AWS accounts, and instance offerings can differ. Verify that `t3.small` is offered in your chosen zone using the staging identity. The offering check does not guarantee launch capacity. [AWS Availability Zone mappings](https://docs.aws.amazon.com/global-infrastructure/latest/regions/az-ids.html) · [EC2 offering check](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-instance-type-offerings.html)

```sh
zone=us-east-1d
aws ec2 describe-instance-type-offerings --region us-east-1 \
  --location-type availability-zone \
  --filters "Name=location,Values=$zone" "Name=instance-type,Values=t3.small"
```

## Offline checks

```sh
terraform fmt -check -recursive deploy/terraform
terraform -chdir=deploy/terraform/staging init -backend=false -lockfile=readonly
terraform -chdir=deploy/terraform/staging validate
```

Provider installation needs network access. Validation does not prove account permissions, AMI availability or successful boot. A real plan needs AWS credentials, account access and a valid AMI. Plans and state contain account identifiers and infrastructure metadata. Keep them in an approved encrypted private location with locking and restricted access. Never commit them.

## Deployment procedure

These steps require separate explicit approval of the region, budget and duration. Nothing is deployed by running the offline checks.

1. Confirm the staging identity, zone and instance offering, unique deployment ID, approved AMI, existing runtime profile, and secret name. Use private variables and dedicated state. Check for named resource collisions.
2. Review a targeted ECR-only plan and apply it with separate authorization. Build and test the exact Linux/amd64 image, upload it to the immutable repository under a separate approval, and verify the registry digest. Set `image_digest` to that digest.
3. Review and separately approve a network-only plan. Resolve the deployment-scoped IAM policies using the resulting network IDs, and preserve cleanup grants through transitions.
4. Review a fresh full plan with the verified image digest. Require a successful EC2 launch authorization dry run before approving compute.
5. Use an approved SSM port-forwarding policy scoped to the instance ID. Verify authenticated simulated inference, telemetry, metrics, logs, and restart persistence. Begin teardown by minute 75, finish within two hours, and verify absence independently. The campaign watchdog and cleanup helper are private tools outside this repository.

## Acceptance checklist

- Verify the ECR digest matches the tested image and the container is healthy.
- Check health and readiness, authorized inference and rejection of missing or invalid credentials.
- Submit simulated inference and verify its provenance, persisted telemetry and authenticated metrics.
- Inspect CloudWatch logs and the EC2 status alarm. The alarm has no notification action by default.
- Have an authorized administrator restart the systemd service using Run Command. Verify telemetry survives and the container recovers.
- If rollback is in scope, review the replacement and volume attachment plan before testing a previously approved image digest. Rollback remains untested.
- Destroy temporary resources, confirm the EC2 instance, EBS volumes, ECR images, log group and networking are gone, and check billing.

## Cleanup and limitations

Review a destroy plan before `terraform -chdir=deploy/terraform/staging destroy`. ECR has force deletion disabled. Remove only the approved staging images from the repository before destroy. The separate data volume and logs are destroyed by Terraform. Export any approved data first. The root volume is deleted on termination. Remove the externally managed SecureString separately only if it was created for this staging exercise. Verify no snapshots, images, volumes or other billable resources remain.

A boot-time 90-minute shutdown timer reduces runaway compute exposure. It is not a billing cap and does not remove storage, logs or registry charges. The timer is not persistent across a reboot. Set a calendar reminder and budget alerts, then perform teardown. Outbound transfer and unexpected log volume can add charges. The staging deployment passed acceptance. Automatic teardown failed, and manual cleanup was verified. The corrected automatic path has not been retested live. SQLite is single-host storage and the API has no multi-host failover. Metrics are process-local. Port-forwarded session contents are not logged by Session Manager.

## Cost estimate

Illustrative on-demand us-east-1 pricing in USD, two hours of compute and a teardown immediately afterward. No credits or free-tier discounts are assumed. Rates and taxes can change. Verify the quote in your account before approval.

| Item | Assumption | Estimated cost |
| --- | --- | ---: |
| EC2 Linux | t3.small, 2 hours at $0.0208/hour | $0.0416 |
| Public IPv4 | 1 address, 2 hours at $0.005/hour | $0.0100 |
| EBS gp3 | 16 GB root + 8 GB data, $0.08/GB-month, 2 hours / 730 | $0.0053 |
| ECR | 0.5 GB, $0.10/GB-month, 2 hours / 730 | $0.0001 |
| CloudWatch Logs | 0.01 GB ingestion at $0.50/GB, small storage | $0.0050 |
| CloudWatch alarm | 1 standard alarm, approximately $0.10/month, 2 hours | $0.0003 |
| SSM standard SecureString | Standard parameter, default key, low request volume | $0.0000 |
| Data transfer | Small outbound traffic allowance | $0.10 |
| ALB, NAT, RDS, Secrets Manager | Not deployed | $0 |

Estimated total approximately $0.17, including the transfer allowance. This is a planning estimate, not a hard cap. CPU surplus credits, extra logs, transfer, KMS customer keys, image scanning options and delayed cleanup can increase costs. An idle stopped instance still incurs EBS and other retained-resource charges. No account credits or free-tier eligibility have been verified.

Pricing references include [EC2](https://aws.amazon.com/ec2/pricing/on-demand/), [EC2 regional example](https://docs.aws.amazon.com/prescriptive-guidance/latest/optimize-costs-microsoft-workloads/welcome.html), [VPC](https://aws.amazon.com/vpc/pricing/), [EBS](https://aws.amazon.com/ebs/pricing/), [ECR](https://aws.amazon.com/ecr/pricing/), [CloudWatch](https://aws.amazon.com/cloudwatch/pricing/), and [Systems Manager](https://aws.amazon.com/systems-manager/pricing/). Compare [Fargate pricing](https://aws.amazon.com/fargate/pricing/) for the alternative. Prices reviewed 2026-12-21.

## Security review

The security group has no ingress. The instance requires IMDSv2. ECR pulls use a digest and an immutable repository. The fixed instance role is bounded to the named parameter and repository. ECR authorization requires a wildcard resource. The administrator grants the required SSM managed-node actions to the fixed role and limits its effective permissions with the reviewed boundary. KMS decrypt is restricted by service and parameter encryption context. The operator needs a separately scoped IAM policy allowing only the intended instance and port-forwarding document. Restrict shell and command execution permissions separately.

The secret is retrieved at runtime and is absent from Terraform inputs, state and user data. The Docker daemon and host root can inspect container environment variables, so restrict host access. The container runs as non-root with a read-only root filesystem and dropped capabilities. The data volume is encrypted, and both SQLite files persist across container restarts. Volume destruction deletes staging data. The T3 instance uses standard CPU credits to avoid surplus-credit charges, with possible throttling. The host alarm is informational until an approved notification target is configured.

A single host, broad outbound access, static bearer credentials and local SQLite limit this design to private staging. Review the AMI, IAM policies, network paths and actual boot behavior during the authorized live test. The application has no automatic backup or failover in this design.

## Live smoke commands after approval

With the SSM tunnel open and the API key securely loaded into the operator's environment, use a local HTTP client to send the bearer header without recording it in logs. Check `GET /health` and `GET /ready` for 200. A request to `POST /v1/inference` without a bearer header must return 401. Send the same endpoint an authenticated JSON body with `{"prompt":"staging smoke","stream":false,"experiment_id":"staging-smoke"}`. Verify `telemetry.provenance` is `simulated`. Query `GET /v1/telemetry/summary?experiment_id=staging-smoke` and authenticated `GET /metrics`. Record only sanitized results privately.

For a restart, have an explicitly authorized administrator use Run Command on the verified instance to run `systemctl restart yieldops.service`. Reconnect the tunnel if needed and check the summary again. For rollback, set the previously tested digest, review the replacement plan and repeat the checks. The data volume must remain attached to the replacement in the same availability zone. The service restart and telemetry check passed during staging. The rollback procedure remains untested.

Session Manager port forwarding does not log the contents of the tunnel. Restrict session permissions and use account audit controls. The instance shutdown timer starts at initial boot and is only a safeguard. Terminating the instance alone does not remove all billable resources.

## Image publication commands

After authorization and the ECR-only apply, use the repository URL from Terraform output as `REPOSITORY`. Set `AWS_REGION` to the approved region. Use a unique immutable tag for the exact tested commit. The commands below create billable resources or upload an image when run against AWS.

```sh
REPOSITORY=$(terraform -chdir=deploy/terraform/staging output -raw repository_url)
TAG=$(git rev-parse HEAD)
aws ecr get-login-password --region "$AWS_REGION" |
  docker login --username AWS --password-stdin "${REPOSITORY%%/*}"
docker buildx build --platform linux/amd64 --load -t "yieldops:$TAG" .
docker run --rm --network none --entrypoint python "yieldops:$TAG" -c 'import yieldops.api.main'
docker tag "yieldops:$TAG" "$REPOSITORY:$TAG"
docker push "$REPOSITORY:$TAG"
aws ecr describe-images --region "$AWS_REGION" \
  --repository-name "${REPOSITORY##*/}" --image-ids "imageTag=$TAG" \
  --query 'imageDetails[0].imageDigest' --output text
```

The staging validation used crane to upload the approved image from an OCI layout over a mobile hotspot. The commands above are an example Docker workflow. Record the verified registry digest in the private variables. Validate the full image with the repository's container smoke script before pushing. A successful import alone does not establish container acceptance. Log out of the registry after the upload.

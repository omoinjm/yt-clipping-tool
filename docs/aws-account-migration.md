# AWS Account Migration and Infrastructure Recovery

This runbook rebuilds the Clipper AWS infrastructure in a new AWS account.
The CDK stack is reproducible, but this is a rebuild rather than an automatic
restore. Deleted data is recoverable only from backups.

## 1. Prepare the new AWS account — manual

In the AWS console:

1. Create the account and configure billing, payment, MFA, and an administrator
   or SSO user.
2. Enable `eu-west-1`.
3. Request or confirm AWS Batch GPU Spot quota. The stack needs at least 8
   accelerated vCPUs and can use up to 16.
4. In Amazon Bedrock, enable Anthropic Claude model access and complete the
   Anthropic use-case form if requested.
5. Confirm the account can create VPC, ECR, S3, Batch, CodeBuild, Lambda, SNS,
   CloudWatch Logs, Budgets, and IAM resources.

Authenticate locally:

```bash
aws login --remote
aws sts get-caller-identity
export AWS_REGION=eu-west-1
```

Verify that the returned account ID is the new account.

## 2. Update Infisical — manual

The `njmtech-clipping` project can remain in place, but its AWS authentication
identity must trust the new account.

In Infisical:

1. Open project `njmtech-clipping`.
2. Create or edit the `clipper-batch` machine identity.
3. Configure AWS Auth with:
   - Allowed account: `<NEW_AWS_ACCOUNT_ID>`
   - Principal:

     ```text
     arn:aws:sts::<NEW_AWS_ACCOUNT_ID>:assumed-role/clipper-batch-job
     ```

4. Keep the identity as a Viewer on the project.
5. Confirm these production values exist:

   ```text
   CLIPPER_API_URL
   ALERT_EMAIL
   INFISICAL_IDENTITY_ID
   INFISICAL_PROJECT_ID
   ```

`INFISICAL_IDENTITY_ID` must contain the new or updated identity ID.

## 3. Bootstrap CDK — automated

From the repository root:

```bash
npm ci

ACCOUNT_ID=$(aws sts get-caller-identity \
  --query Account \
  --output text)

npx cdk bootstrap "aws://${ACCOUNT_ID}/eu-west-1"
```

## 4. Deploy AWS infrastructure — automated

Run CDK through Infisical:

```bash
infisical run --env prod -- \
  npm run deploy \
  --workspace @clipper/infra \
  -- \
  --require-approval never
```

The stack creates the S3 work bucket, ECR repositories, CodeBuild project,
Batch environments and queues, IAM roles, logs, budget, cost guard, SNS
topics, and Lambda function.

Capture the outputs:

```bash
aws cloudformation describe-stacks \
  --stack-name Clipper \
  --query 'Stacks[0].Outputs' \
  --output table
```

## 5. Update the new S3 output in Infisical — manual/automated

Update the production Infisical value:

```text
CLIPPER_S3_BUCKET=<WorkBucketName output>
```

`CLIPPER_API_URL` and `INFISICAL_PROJECT_ID` normally remain unchanged. Update
`INFISICAL_IDENTITY_ID` if the identity was recreated.

## 6. Build and publish Batch images — automated

After infrastructure succeeds:

```bash
./tooling/scripts/build-image.sh
```

This uploads the source archive to S3 and starts CodeBuild, which publishes the
`clipper` GPU image and `clipper-render` CPU rendering image.

Verify both repositories:

```bash
aws ecr describe-images --repository-name clipper --region eu-west-1
aws ecr describe-images --repository-name clipper-render --region eu-west-1
```

## 7. Configure GitHub Actions — automated after AWS authentication

Create a new GitHub OIDC deployment role in the new account. Its trust policy
must use this repository's immutable subject prefix:

```bash
gh api repos/omoinjm/yt-clipping-tool/actions/oidc/customization/sub \
  --jq .sub_claim_prefix
```

Trust the resulting prefix with `:*` appended, for example:

```text
repo:omoinjm@<immutable-id>/yt-clipping-tool@<immutable-id>:*
```

Set the role ARN:

```bash
gh secret set AWS_DEPLOY_ROLE_ARN \
  --env production \
  --repo omoinjm/yt-clipping-tool \
  --body arn:aws:iam::<NEW_AWS_ACCOUNT_ID>:role/github-deploy-yt-clipping-tool
```

Update GitHub production variables from Infisical:

```bash
infisical secrets-manager secrets export \
  --env prod \
  --format json \
  > /tmp/infisical-prod.json

for name in \
  CLIPPER_API_URL \
  ALERT_EMAIL \
  INFISICAL_IDENTITY_ID \
  INFISICAL_PROJECT_ID; do
  value=$(jq -r --arg name "$name" \
    '.[] | select(.key == $name) | .value' \
    /tmp/infisical-prod.json)

  gh variable set "$name" \
    --env production \
    --repo omoinjm/yt-clipping-tool \
    --body "$value"
done

rm -f /tmp/infisical-prod.json
```

## 8. Run GitHub Actions — automated

Run infrastructure first:

```bash
gh workflow run "AWS infrastructure" \
  --repo omoinjm/yt-clipping-tool \
  --ref main
```

After it succeeds, run the image build:

```bash
gh workflow run "Batch image" \
  --repo omoinjm/yt-clipping-tool \
  --ref main
```

## 9. Cloudflare configuration

### Existing Cloudflare resources retained

No Worker or D1 recreation is needed. Verify that:

- `CLIPPER_API_URL` still points to the existing Worker.
- R2 credentials remain valid.
- The new Batch job can authenticate to Infisical and R2.

### Cloudflare migration required — manual

Create or configure the Worker, D1 database, R2 bucket, Access service token,
custom domain, DNS record, Worker secrets, and D1 migrations. Then update
Infisical with the new Worker URL and credentials and redeploy the dashboard.

## 10. Data recovery limitations

| Resource | Recovery |
|---|---|
| S3 work/source data | Restore from an external backup |
| ECR images | Rebuild with `build-image.sh` |
| CloudWatch logs | Not recoverable unless exported |
| AWS Batch jobs | Must be resubmitted |
| Cloudflare R2 | Preserved unless explicitly deleted |
| Cloudflare D1 | Preserved unless explicitly deleted |
| Infisical secrets | Preserved in the Infisical project |
| GitHub configuration | Reapply with `gh` |

Safe order:

```text
New AWS account
→ manual quotas and Bedrock setup
→ Infisical identity update
→ CDK bootstrap
→ CDK deploy
→ update S3 output in Infisical
→ build Batch images
→ configure GitHub OIDC
→ run GitHub workflows
→ verify the dashboard and submit a test job
```

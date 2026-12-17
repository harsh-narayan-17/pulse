#!/usr/bin/env bash
# One-time Google Cloud setup for Pulse. Safe to re-run: every step checks first.
#
#   PROJECT_ID=pulse-prod-1234 BILLING_ACCOUNT=XXXXXX-XXXXXX-XXXXXX infra/gcp/setup.sh
#   infra/gcp/setup.sh warm     # after the first deploy: the warm-up ping
#
# Everything here fits Google's free tier. The budget kill switch turns billing off if
# spend ever goes above BUDGET_AMOUNT (default 1 unit of the billing currency). Only
# free-tier allowances are subtracted from spend: trial or promotional credits are not,
# so paid usage trips the switch even while credits would have covered it.
set -euo pipefail

: "${PROJECT_ID:?Set PROJECT_ID}"
REGION="${REGION:-us-east4}"
GITHUB_REPO="${GITHUB_REPO:-harsh-narayan-17/pulse}"
BUDGET_AMOUNT="${BUDGET_AMOUNT:-1}"
HERE="$(cd "$(dirname "$0")" && pwd)"

RUNTIME_SA="pulse-api@${PROJECT_ID}.iam.gserviceaccount.com"
DEPLOY_SA="pulse-deployer@${PROJECT_ID}.iam.gserviceaccount.com"
KILL_SA="pulse-kill-switch@${PROJECT_ID}.iam.gserviceaccount.com"
SECRETS=(pulse-database-url pulse-jwt-secret pulse-proxy-secret pulse-smtp-password)

step() { printf '\n\033[1m== %s\033[0m\n' "$*"; }
exists() { "$@" >/dev/null 2>&1; }

gcloud config set project "$PROJECT_ID" >/dev/null

# --- Warm-up ping (run after the first deploy) -----------------------------------------
if [[ "${1:-}" == "warm" ]]; then
  url=$(gcloud run services describe pulse-api --region "$REGION" --format 'value(status.url)')
  step "Warm-up ping every 5 minutes -> $url/health"
  # /health never touches the database, so Neon can still sleep (and save its hours).
  args=(--location "$REGION" --schedule "*/5 * * * *" --uri "$url/health"
    --http-method GET --attempt-deadline 30s)
  if exists gcloud scheduler jobs describe pulse-warm --location "$REGION"; then
    gcloud scheduler jobs update http pulse-warm "${args[@]}" --quiet
  else
    gcloud scheduler jobs create http pulse-warm "${args[@]}" --quiet
  fi
  echo "Done. Cloud Scheduler allows 3 free jobs per billing account; this uses 1."
  exit 0
fi

: "${BILLING_ACCOUNT:?Set BILLING_ACCOUNT (gcloud billing accounts list)}"

step "Billing account linked"
if [[ "$(gcloud billing accounts describe "$BILLING_ACCOUNT" --format 'value(open)')" != "True" ]]; then
  echo "Billing account $BILLING_ACCOUNT is closed. Reopen it (or start a new one) at"
  echo "https://console.cloud.google.com/billing, then run this again."
  exit 1
fi
if [[ "$(gcloud billing projects describe "$PROJECT_ID" --format 'value(billingAccountName)')" \
  != "billingAccounts/$BILLING_ACCOUNT" ]]; then
  gcloud billing projects link "$PROJECT_ID" --billing-account "$BILLING_ACCOUNT"
fi
PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format 'value(projectNumber)')

step "APIs"
gcloud services enable \
  run.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com \
  cloudscheduler.googleapis.com iam.googleapis.com iamcredentials.googleapis.com \
  sts.googleapis.com cloudbilling.googleapis.com billingbudgets.googleapis.com \
  pubsub.googleapis.com cloudfunctions.googleapis.com cloudbuild.googleapis.com \
  eventarc.googleapis.com

step "Image registry (keeps the 3 newest images: 0.5 GB is free)"
if ! exists gcloud artifacts repositories describe pulse --location "$REGION"; then
  gcloud artifacts repositories create pulse --repository-format docker --location "$REGION"
fi
gcloud artifacts repositories set-cleanup-policies pulse --location "$REGION" \
  --policy "$HERE/registry-cleanup.json" --no-dry-run --quiet

step "Service accounts"
for sa in pulse-api pulse-deployer pulse-kill-switch; do
  exists gcloud iam service-accounts describe "$sa@${PROJECT_ID}.iam.gserviceaccount.com" ||
    gcloud iam service-accounts create "$sa"
done

step "Secrets (values are never printed)"
create_secret() { # name, value
  if exists gcloud secrets describe "$1"; then
    echo "  $1 exists (kept)"
  else
    printf '%s' "$2" | gcloud secrets create "$1" --data-file=- --replication-policy automatic
  fi
}
prompt_secret() { # name, question, [value from the environment]
  if exists gcloud secrets describe "$1"; then
    echo "  $1 exists (kept)"
    return
  fi
  local value="${3:-}"
  if [[ -z "$value" && ! -t 0 ]]; then
    echo "  $1 skipped (no terminal to ask in). Add it later with:"
    echo "    gcloud secrets create $1 --data-file=- --replication-policy automatic"
    echo "  (type the value, press Enter, then Ctrl-D), and re-run this script."
    return
  fi
  while [[ -z "$value" ]]; do read -rsp "  $2: " value && echo; done
  create_secret "$1" "$value"
}
# The Neon link (`neon init`) keeps the direct production URL in the git-ignored root
# .env.local; use it rather than asking for it to be pasted.
env_local_value() {
  local file="$HERE/../../.env.local"
  [[ -f "$file" ]] || return 0
  sed -nE "s/^$1=[\"']?([^\"']*)[\"']?$/\1/p" "$file" | head -1
}
create_secret pulse-jwt-secret "$(openssl rand -base64 48 | tr -d '\n')"
create_secret pulse-proxy-secret "$(openssl rand -hex 32)"
prompt_secret pulse-database-url "Neon connection string (direct, not -pooler)" \
  "$(env_local_value DATABASE_URL_UNPOOLED)"
prompt_secret pulse-smtp-password "Gmail app password (16 letters)" "${SMTP_APP_PASSWORD:-}"
for secret in "${SECRETS[@]}"; do
  exists gcloud secrets describe "$secret" || continue
  gcloud secrets add-iam-policy-binding "$secret" --member "serviceAccount:$RUNTIME_SA" \
    --role roles/secretmanager.secretAccessor --quiet >/dev/null
done

step "Deploy permissions (GitHub Actions, main branch only, no stored keys)"
gcloud projects add-iam-policy-binding "$PROJECT_ID" --member "serviceAccount:$DEPLOY_SA" \
  --role roles/run.admin --condition None --quiet >/dev/null
gcloud artifacts repositories add-iam-policy-binding pulse --location "$REGION" \
  --member "serviceAccount:$DEPLOY_SA" --role roles/artifactregistry.writer --quiet >/dev/null
gcloud iam service-accounts add-iam-policy-binding "$RUNTIME_SA" \
  --member "serviceAccount:$DEPLOY_SA" --role roles/iam.serviceAccountUser --quiet >/dev/null

if ! exists gcloud iam workload-identity-pools describe github --location global; then
  gcloud iam workload-identity-pools create github --location global --display-name "GitHub"
fi
if ! exists gcloud iam workload-identity-pools providers describe github-oidc \
  --workload-identity-pool github --location global; then
  gcloud iam workload-identity-pools providers create-oidc github-oidc \
    --workload-identity-pool github --location global \
    --issuer-uri "https://token.actions.githubusercontent.com" \
    --attribute-mapping "google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref" \
    --attribute-condition "assertion.repository == '$GITHUB_REPO' && assertion.ref == 'refs/heads/main'"
fi
POOL="projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/github"
gcloud iam service-accounts add-iam-policy-binding "$DEPLOY_SA" \
  --member "principalSet://iam.googleapis.com/$POOL/attribute.repository/$GITHUB_REPO" \
  --role roles/iam.workloadIdentityUser --quiet >/dev/null

step "Billing kill switch"
exists gcloud pubsub topics describe billing-kill-switch ||
  gcloud pubsub topics create billing-kill-switch
# Lets the function detach the billing account from this project (and nothing else).
gcloud projects add-iam-policy-binding "$PROJECT_ID" --member "serviceAccount:$KILL_SA" \
  --role roles/billing.projectManager --condition None --quiet >/dev/null
gcloud projects add-iam-policy-binding "$PROJECT_ID" --member "serviceAccount:$KILL_SA" \
  --role roles/run.invoker --condition None --quiet >/dev/null
gcloud functions deploy pulse-kill-switch --gen2 --region "$REGION" \
  --runtime python313 --source "$HERE/kill-switch" --entry-point stop_billing \
  --trigger-topic billing-kill-switch --service-account "$KILL_SA" \
  --trigger-service-account "$KILL_SA" --set-env-vars "PROJECT_ID=$PROJECT_ID" \
  --memory 256Mi --max-instances 1 --quiet

CURRENCY=$(gcloud billing accounts describe "$BILLING_ACCOUNT" --format 'value(currencyCode)')
if ! grep -qx "Pulse zero-cost guard" < <(gcloud billing budgets list \
  --billing-account "$BILLING_ACCOUNT" --format 'value(displayName)'); then
  gcloud billing budgets create --billing-account "$BILLING_ACCOUNT" \
    --display-name "Pulse zero-cost guard" \
    --budget-amount "${BUDGET_AMOUNT}${CURRENCY}" \
    --filter-projects "projects/$PROJECT_ID" \
    --credit-types-treatment include-specified-credits --filter-credit-types FREE_TIER \
    --threshold-rule percent=0.5 --threshold-rule percent=1.0 \
    --notifications-rule-pubsub-topic "projects/$PROJECT_ID/topics/billing-kill-switch"
fi

step "Done. Set these GitHub repository variables (Settings > Secrets and variables > Actions > Variables):"
cat <<EOF
  GCP_PROJECT_ID   = $PROJECT_ID
  GCP_REGION       = $REGION
  GCP_WIF_PROVIDER = $POOL/providers/github-oidc
  GCP_DEPLOY_SA    = $DEPLOY_SA
  GCP_RUNTIME_SA   = $RUNTIME_SA
  WEB_URL          = https://<your-project>.vercel.app
  SMTP_USERNAME    = <the Gmail address>
  SENTRY_DSN       = <optional>
Then see docs/deployment.md for the GitHub secrets, Vercel, the first deploy and 'setup.sh warm'.
EOF

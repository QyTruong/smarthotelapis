#!/bin/bash

set -e

ENV_FILE=".env.development"
STRIPE_SERVICE="stripe"

echo "[1/4] Starting Stripe CLI..."

docker compose up -d "$STRIPE_SERVICE"

echo "[2/4] Waiting for webhook secret..."

SECRET=""

for i in {1..60}; do
    SECRET=$(docker compose logs --no-color "$STRIPE_SERVICE" 2>&1 \
        | grep -oE 'whsec_[a-zA-Z0-9]+' \
        | tail -n 1 || true)

    if [[ -n "$SECRET" ]]; then
        break
    fi

    sleep 1
done

if [[ -z "$SECRET" ]]; then
    echo "ERROR: Cannot retrieve Stripe webhook secret"
    exit 1
fi

echo "[3/4] Updating $ENV_FILE..."

touch "$ENV_FILE"

if grep -q '^STRIPE_WEBHOOK_SECRET=' "$ENV_FILE"; then
    sed -i "s|^STRIPE_WEBHOOK_SECRET=.*|STRIPE_WEBHOOK_SECRET=$SECRET|" "$ENV_FILE"
else
    echo "STRIPE_WEBHOOK_SECRET=$SECRET" >> "$ENV_FILE"
fi

echo "[4/4] Done!"
echo "Webhook secret has been synchronized."

#!/bin/bash

set -e

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

COMPOSE_FILE="./docker-compose.yml"
ENV_FILE="./.env.development"
STRIPE_SERVICE="stripe"

echo -e "${GREEN}========== DOCKER STARTUP ==========${NC}"

# 1. Start Docker service
echo -e "${YELLOW}[1/6] Starting Docker service...${NC}"

sudo systemctl start docker

if ! systemctl is-active --quiet docker; then
    echo -e "${RED}[ERROR] Cannot start Docker service!${NC}"
    exit 1
fi

echo -e "${GREEN}[OK] Docker service is running.${NC}"

# 2. Check Docker Compose
if ! docker compose version &> /dev/null; then
    echo -e "${RED}[ERROR] Docker Compose plugin not found!${NC}"
    exit 1
fi

echo -e "${GREEN}[OK] Docker Compose is available.${NC}"

# 3. Check Docker permission
if docker info &> /dev/null; then
    COMPOSE=(docker compose)
else
    echo -e "${YELLOW}[INFO] Using sudo for Docker Compose...${NC}"
    COMPOSE=(sudo docker compose)
fi

# 4. Check required files
if [[ ! -f "$COMPOSE_FILE" ]]; then
    echo -e "${RED}[ERROR] Compose file not found: $COMPOSE_FILE${NC}"
    exit 1
fi

if [[ ! -f "$ENV_FILE" ]]; then
    echo -e "${RED}[ERROR] Environment file not found: $ENV_FILE${NC}"
    exit 1
fi

# 5. Validate Compose configuration
echo -e "${YELLOW}[2/6] Validating Compose configuration...${NC}"

"${COMPOSE[@]}" \
    --env-file "$ENV_FILE" \
    -f "$COMPOSE_FILE" \
    config -q

echo -e "${GREEN}[OK] Compose configuration is valid.${NC}"

# 6. Start containers
echo -e "${YELLOW}[3/6] Starting containers...${NC}"

"${COMPOSE[@]}" \
    --env-file "$ENV_FILE" \
    -f "$COMPOSE_FILE" \
    up -d --force-recreate

echo -e "${GREEN}[OK] Containers started.${NC}"

# 7. Retrieve Stripe webhook secret
echo -e "${YELLOW}[4/6] Retrieving Stripe webhook secret...${NC}"

SECRET=""

for i in {1..60}; do

    SECRET=$("${COMPOSE[@]}" \
        --env-file "$ENV_FILE" \
        -f "$COMPOSE_FILE" \
        logs --no-color --tail=100 "$STRIPE_SERVICE" 2>&1 \
        | grep -oE 'whsec_[a-zA-Z0-9]+' \
        | tail -n 1 || true)

    if [[ -n "$SECRET" ]]; then
        break
    fi

    sleep 1
done

if [[ -z "$SECRET" ]]; then
    echo -e "${RED}[ERROR] Cannot retrieve Stripe webhook secret!${NC}"
    echo -e "${YELLOW}[INFO] Check Stripe container logs:${NC}"

    "${COMPOSE[@]}" \
        --env-file "$ENV_FILE" \
        -f "$COMPOSE_FILE" \
        logs --tail=50 "$STRIPE_SERVICE"

    exit 1
fi

echo -e "${GREEN}[OK] Stripe webhook secret retrieved.${NC}"

# 8. Update .env.development
echo -e "${YELLOW}[5/6] Updating environment file...${NC}"

if grep -q '^STRIPE_WEBHOOK_SECRET=' "$ENV_FILE"; then

    sed -i "s|^STRIPE_WEBHOOK_SECRET=.*|STRIPE_WEBHOOK_SECRET=$SECRET|" "$ENV_FILE"

else

    echo "STRIPE_WEBHOOK_SECRET=$SECRET" >> "$ENV_FILE"

fi

echo -e "${GREEN}[OK] Webhook secret synchronized.${NC}"

# 9. Show container status
echo -e "${YELLOW}[6/6] Container status:${NC}"

"${COMPOSE[@]}" \
    --env-file "$ENV_FILE" \
    -f "$COMPOSE_FILE" \
    ps

echo -e "${GREEN}========== DOCKER STARTED SUCCESSFULLY ==========${NC}"



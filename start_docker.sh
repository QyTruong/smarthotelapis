#!/bin/bash

set -e

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}========== DOCKER STARTUP ==========${NC}"


# 1. Start Docker service
echo -e "${YELLOW}[1/4] Starting Docker service...${NC}"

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

# 4. Check compose file
if [[ ! -f compose.yaml && \
      ! -f compose.yml && \
      ! -f docker-compose.yaml && \
      ! -f docker-compose.yml ]]; then
    echo -e "${RED}[ERROR] No Docker Compose file found in current directory!${NC}"
    exit 1
fi

# 5. Start containers
echo -e "${YELLOW}[2/4] Validating Compose configuration...${NC}"
"${COMPOSE[@]}" \
    --env-file "$ENV_FILE" \
    -f "$COMPOSE_FILE" \
    config -q

echo -e "${YELLOW}[3/4] Starting containers...${NC}"
"${COMPOSE[@]}" up -d

# 6. Show container status
echo -e "${YELLOW}[4/4] Container status:${NC}"
"${COMPOSE[@]}" ps

echo -e "${GREEN}========== DOCKER STARTED SUCCESSFULLY ==========${NC}"


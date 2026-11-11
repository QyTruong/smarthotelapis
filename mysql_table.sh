#!/bin/bash

set -e

# Configuration
ENV_FILE=".env.development"
SERVICE="db"

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m'

# 1. Check arguments
if [[ $# -ne 1 ]]; then
    echo "Usage: ./mysql_table.sh <table_name>"
    exit 1
fi

TABLE="$1"

# 2. Check environment file
if [[ ! -f "$ENV_FILE" ]]; then
    echo -e "${RED}[ERROR] $ENV_FILE not found!${NC}"
    exit 1
fi

# 3. Check Docker container
CONTAINER=$(docker compose --env-file "$ENV_FILE" ps -q "$SERVICE")

if [[ -z "$CONTAINER" ]]; then
    echo -e "${RED}[ERROR] MySQL container is not running!${NC}"
    exit 1
fi

# 4. Get database credentials
set -a
source "$ENV_FILE"
set +a

# 5. Validate table name
if [[ ! "$TABLE" =~ ^[a-zA-Z0-9_]+$ ]]; then
    echo -e "${RED}[ERROR] Invalid table name!${NC}"
    exit 1
fi

# 6. Execute SQL
echo -e "${GREEN}========== TABLE: $TABLE ==========${NC}"

docker compose --env-file "$ENV_FILE" exec -T "$SERVICE" \
    mysql -u "$MYSQL_DATABASE_USER" -p"$MYSQL_DATABASE_PASSWORD" \
    "$MYSQL_DATABASE_NAME" \
    -e "SELECT * FROM \`$TABLE\`;"

echo -e "${GREEN}========== DONE ==========${NC}"


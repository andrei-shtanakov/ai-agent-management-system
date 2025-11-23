#!/bin/bash

# Script to run integration tests with Podman or Docker Compose
# This script:
# 1. Checks for podman-compose or docker-compose
# 2. Ensures .env file exists
# 3. Runs integration tests with pytest
# 4. Cleans up test containers

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}🧪 AI Agent Management System - Integration Tests${NC}"
echo ""

# Check for compose command
COMPOSE_CMD=""
if command -v podman-compose &> /dev/null; then
    COMPOSE_CMD="podman-compose"
    echo -e "${GREEN}✓${NC} Found podman-compose"
elif command -v docker-compose &> /dev/null; then
    COMPOSE_CMD="docker-compose"
    echo -e "${GREEN}✓${NC} Found docker-compose"
else
    echo -e "${RED}✗${NC} Neither podman-compose nor docker-compose found"
    echo "Please install one of them:"
    echo "  - Podman: brew install podman && pip install podman-compose"
    echo "  - Docker: brew install docker docker-compose"
    exit 1
fi

# Check for .env file
if [ ! -f .env ]; then
    echo -e "${YELLOW}⚠${NC}  .env file not found"
    if [ -f .env.example ]; then
        echo "Creating .env from .env.example..."
        cp .env.example .env
        echo -e "${YELLOW}⚠${NC}  Please edit .env and add your API keys and passwords"
        exit 1
    else
        echo -e "${RED}✗${NC} .env.example not found"
        exit 1
    fi
fi

# Check for required environment variables
source .env
if [ -z "$POSTGRES_PASSWORD" ] || [ -z "$RABBITMQ_PASSWORD" ]; then
    echo -e "${RED}✗${NC} Required environment variables not set in .env"
    echo "Please set: POSTGRES_PASSWORD, RABBITMQ_PASSWORD"
    exit 1
fi

echo -e "${GREEN}✓${NC} Environment configured"
echo ""

# Run integration tests
echo -e "${GREEN}🚀 Running integration tests...${NC}"
echo ""

# Set pytest markers to run only integration tests
export PYTEST_MARKERS="-m integration"

# Run pytest with integration tests
pytest tests/integration/ \
    -v \
    --tb=short \
    --color=yes \
    -m integration \
    "$@"

TEST_EXIT_CODE=$?

echo ""
if [ $TEST_EXIT_CODE -eq 0 ]; then
    echo -e "${GREEN}✅ All integration tests passed!${NC}"
else
    echo -e "${RED}❌ Some integration tests failed${NC}"
fi

exit $TEST_EXIT_CODE

#!/bin/bash

# Monitoring Verification Script
# This script checks if Prometheus and Grafana are accessible and collecting metrics

set -e

echo "=== AI Agent Management System - Monitoring Verification ==="
echo ""

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
PROMETHEUS_URL="${PROMETHEUS_URL:-http://localhost:9090}"
GRAFANA_URL="${GRAFANA_URL:-http://localhost:3001}"
MAX_RETRIES=3
RETRY_DELAY=2

# Function to check if a service is accessible
check_service() {
    local service_name=$1
    local url=$2
    local endpoint=$3
    
    echo -n "Checking $service_name at $url$endpoint... "
    
    for i in $(seq 1 $MAX_RETRIES); do
        if curl -s -f -o /dev/null "$url$endpoint"; then
            echo -e "${GREEN}✓ OK${NC}"
            return 0
        fi
        
        if [ $i -lt $MAX_RETRIES ]; then
            sleep $RETRY_DELAY
        fi
    done
    
    echo -e "${RED}✗ FAILED${NC}"
    return 1
}

# Function to check Prometheus metrics
check_prometheus_metrics() {
    echo ""
    echo "=== Checking Prometheus Metrics ==="
    
    # Check if Prometheus is up
    if ! check_service "Prometheus" "$PROMETHEUS_URL" "/-/healthy"; then
        echo -e "${RED}Prometheus is not accessible${NC}"
        return 1
    fi
    
    # Check targets
    echo -n "Checking Prometheus targets... "
    targets=$(curl -s "$PROMETHEUS_URL/api/v1/targets" | grep -o '"health":"up"' | wc -l)
    
    if [ "$targets" -gt 0 ]; then
        echo -e "${GREEN}✓ $targets targets UP${NC}"
    else
        echo -e "${YELLOW}⚠ No targets are UP${NC}"
    fi
    
    # Check for specific metrics
    echo ""
    echo "Checking for application metrics:"
    
    metrics=(
        "active_agents_count"
        "tasks_total"
        "task_duration_seconds"
        "http_requests_total"
        "websocket_connections"
        "documents_indexed_total"
    )
    
    for metric in "${metrics[@]}"; do
        echo -n "  - $metric: "
        result=$(curl -s "$PROMETHEUS_URL/api/v1/query?query=$metric" | grep -o '"status":"success"')
        
        if [ -n "$result" ]; then
            echo -e "${GREEN}✓ Found${NC}"
        else
            echo -e "${YELLOW}⚠ Not found${NC}"
        fi
    done
    
    return 0
}

# Function to check Grafana
check_grafana() {
    echo ""
    echo "=== Checking Grafana ==="
    
    # Check if Grafana is up
    if ! check_service "Grafana" "$GRAFANA_URL" "/api/health"; then
        echo -e "${RED}Grafana is not accessible${NC}"
        return 1
    fi
    
    # Check datasources (requires authentication, so we just check the endpoint exists)
    echo -n "Checking Grafana datasources endpoint... "
    status_code=$(curl -s -o /dev/null -w "%{http_code}" "$GRAFANA_URL/api/datasources")
    
    if [ "$status_code" = "401" ] || [ "$status_code" = "200" ]; then
        echo -e "${GREEN}✓ OK (status: $status_code)${NC}"
    else
        echo -e "${YELLOW}⚠ Unexpected status: $status_code${NC}"
    fi
    
    return 0
}

# Function to display access information
display_access_info() {
    echo ""
    echo "=== Access Information ==="
    echo -e "Prometheus UI: ${GREEN}$PROMETHEUS_URL${NC}"
    echo -e "Grafana UI:    ${GREEN}$GRAFANA_URL${NC}"
    echo ""
    echo "Default Grafana credentials:"
    echo "  Username: admin"
    echo "  Password: (set in .env as GRAFANA_PASSWORD)"
    echo ""
}

# Main execution
main() {
    # Check if services are running
    echo "Checking if monitoring services are accessible..."
    echo ""
    
    prometheus_ok=false
    grafana_ok=false
    
    if check_prometheus_metrics; then
        prometheus_ok=true
    fi
    
    if check_grafana; then
        grafana_ok=true
    fi
    
    display_access_info
    
    # Summary
    echo "=== Summary ==="
    if $prometheus_ok && $grafana_ok; then
        echo -e "${GREEN}✓ All monitoring services are operational${NC}"
        echo ""
        echo "Next steps:"
        echo "1. Open Prometheus at $PROMETHEUS_URL"
        echo "2. Check Status > Targets to see all scraped services"
        echo "3. Open Grafana at $GRAFANA_URL"
        echo "4. Navigate to Dashboards to view metrics"
        return 0
    else
        echo -e "${RED}✗ Some monitoring services are not accessible${NC}"
        echo ""
        echo "Troubleshooting:"
        echo "1. Ensure docker-compose or podman-compose is running"
        echo "2. Check that ports 9090 and 3001 are exposed in docker-compose.yml"
        echo "3. Run: docker-compose ps (or podman-compose ps) to check service status"
        echo "4. Check logs: docker-compose logs prometheus grafana"
        return 1
    fi
}

# Run main function
main

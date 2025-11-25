#!/bin/bash

# Script to reduce resource requests/limits in Kubernetes manifests
# for local development on resource-constrained environments (Podman on Mac, etc.)

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}🔧 Reducing resource requests for local development${NC}"
echo ""

# Check if yq is installed (YAML processor)
if ! command -v yq &> /dev/null; then
    echo -e "${YELLOW}⚠️  yq not found. Installing via brew...${NC}"
    if command -v brew &> /dev/null; then
        brew install yq
    else
        echo -e "${RED}❌ Please install yq manually: https://github.com/mikefarah/yq${NC}"
        echo -e "${YELLOW}Alternative: Use the pre-created lightweight manifests in k8s/overlays/local-dev/${NC}"
        exit 1
    fi
fi

# Create backup directory
BACKUP_DIR="k8s-backup-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BACKUP_DIR"

echo -e "${YELLOW}📦 Creating backup in ${BACKUP_DIR}/${NC}"
cp -r k8s "$BACKUP_DIR/"

# Function to reduce resources in a YAML file
reduce_resources() {
    local file=$1
    local temp_file="${file}.tmp"

    echo -e "${YELLOW}Processing: ${file}${NC}"

    # Use yq to update resource requests and limits
    yq eval '
        (.. | select(has("resources")) | .resources.requests.cpu) |= (
            if . then
                (. | sub("m", "") | tonumber) as $cpu |
                if $cpu > 100 then "100m" else . end
            else
                "50m"
            end
        ) |
        (.. | select(has("resources")) | .resources.requests.memory) |= (
            if . then
                (. | sub("Mi", "") | sub("Gi", "000") | tonumber) as $mem |
                if $mem > 256 then "256Mi"
                elif $mem > 128 then "128Mi"
                else . end
            else
                "128Mi"
            end
        ) |
        (.. | select(has("resources")) | .resources.limits.cpu) |= (
            if . then
                (. | sub("m", "") | tonumber) as $cpu |
                if $cpu > 500 then "500m" else . end
            else
                "500m"
            end
        ) |
        (.. | select(has("resources")) | .resources.limits.memory) |= (
            if . then
                (. | sub("Mi", "") | sub("Gi", "000") | tonumber) as $mem |
                if $mem > 512 then "512Mi"
                else . end
            else
                "512Mi"
            end
        )
    ' "$file" > "$temp_file"

    mv "$temp_file" "$file"
    echo -e "${GREEN}✅ Processed: ${file}${NC}"
}

# Process all YAML files in k8s directory
find k8s -name "*.yaml" -type f | while read file; do
    # Skip already processed files
    if [[ "$file" == *"local-dev"* ]]; then
        continue
    fi

    reduce_resources "$file"
done

echo ""
echo -e "${GREEN}✅ Resource reduction complete!${NC}"
echo ""
echo -e "${YELLOW}Backup location: ${BACKUP_DIR}/${NC}"
echo ""
echo -e "${GREEN}Summary of changes:${NC}"
echo "  • CPU requests capped at 100m (was up to 500m+)"
echo "  • Memory requests capped at 256Mi (was up to 1Gi+)"
echo "  • CPU limits capped at 500m (was up to 2000m+)"
echo "  • Memory limits capped at 512Mi (was up to 4Gi+)"
echo ""
echo -e "${YELLOW}To restore original values:${NC}"
echo "  cp -r ${BACKUP_DIR}/k8s/* k8s/"
echo ""

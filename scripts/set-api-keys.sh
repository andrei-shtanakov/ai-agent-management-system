#!/bin/bash

# Script to set LLM API keys in Kubernetes secrets
# Usage: ./scripts/set-api-keys.sh

set -e

NAMESPACE="ai-agents"
SECRET_NAME="llm-api-keys"

echo "==================================================================="
echo "  AI Agent Management System - API Keys Setup"
echo "==================================================================="
echo ""
echo "This script will help you set API keys for LLM providers."
echo ""

# Check if secret exists
if ! kubectl get secret $SECRET_NAME -n $NAMESPACE &> /dev/null; then
    echo "❌ Secret '$SECRET_NAME' not found in namespace '$NAMESPACE'"
    echo "Creating new secret..."
    kubectl create secret generic $SECRET_NAME -n $NAMESPACE \
        --from-literal=anthropic-key="" \
        --from-literal=openai-key=""
fi

echo "Choose which API key(s) to set:"
echo "  1) Anthropic API key only"
echo "  2) OpenAI API key only"
echo "  3) Both"
echo "  4) Exit"
echo ""
read -p "Enter choice [1-4]: " choice

case $choice in
    1)
        echo ""
        echo "📝 Enter your Anthropic API key:"
        echo "   (Get it from: https://console.anthropic.com/settings/keys)"
        read -s -p "Anthropic API Key: " ANTHROPIC_KEY
        echo ""

        if [ -z "$ANTHROPIC_KEY" ]; then
            echo "❌ API key cannot be empty"
            exit 1
        fi

        kubectl patch secret $SECRET_NAME -n $NAMESPACE \
            --type='json' \
            -p="[{'op': 'replace', 'path': '/data/anthropic-key', 'value': '$(echo -n $ANTHROPIC_KEY | base64)'}]"

        echo "✅ Anthropic API key updated successfully"
        ;;
    2)
        echo ""
        echo "📝 Enter your OpenAI API key:"
        echo "   (Get it from: https://platform.openai.com/api-keys)"
        read -s -p "OpenAI API Key: " OPENAI_KEY
        echo ""

        if [ -z "$OPENAI_KEY" ]; then
            echo "❌ API key cannot be empty"
            exit 1
        fi

        kubectl patch secret $SECRET_NAME -n $NAMESPACE \
            --type='json' \
            -p="[{'op': 'replace', 'path': '/data/openai-key', 'value': '$(echo -n $OPENAI_KEY | base64)'}]"

        echo "✅ OpenAI API key updated successfully"
        ;;
    3)
        echo ""
        echo "📝 Enter your Anthropic API key:"
        echo "   (Get it from: https://console.anthropic.com/settings/keys)"
        read -s -p "Anthropic API Key: " ANTHROPIC_KEY
        echo ""

        echo "📝 Enter your OpenAI API key:"
        echo "   (Get it from: https://platform.openai.com/api-keys)"
        read -s -p "OpenAI API Key: " OPENAI_KEY
        echo ""

        if [ -z "$ANTHROPIC_KEY" ] || [ -z "$OPENAI_KEY" ]; then
            echo "❌ API keys cannot be empty"
            exit 1
        fi

        kubectl patch secret $SECRET_NAME -n $NAMESPACE \
            --type='json' \
            -p="[
                {'op': 'replace', 'path': '/data/anthropic-key', 'value': '$(echo -n $ANTHROPIC_KEY | base64)'},
                {'op': 'replace', 'path': '/data/openai-key', 'value': '$(echo -n $OPENAI_KEY | base64)'}
            ]"

        echo "✅ Both API keys updated successfully"
        ;;
    4)
        echo "👋 Exiting..."
        exit 0
        ;;
    *)
        echo "❌ Invalid choice"
        exit 1
        ;;
esac

echo ""
echo "🔄 Restarting agent pools to apply new API keys..."
kubectl rollout restart deployment/research-agent-pool -n $NAMESPACE
kubectl rollout restart deployment/code-agent-pool -n $NAMESPACE
kubectl rollout restart deployment/rag-agent-pool -n $NAMESPACE
kubectl rollout restart deployment/evaluator-agent-pool -n $NAMESPACE

echo ""
echo "⏳ Waiting for pods to be ready..."
sleep 10
kubectl wait --for=condition=ready pod -l component=agent -n $NAMESPACE --timeout=120s

echo ""
echo "✅ API keys set successfully and agent pools restarted!"
echo ""
echo "You can verify by checking agent logs:"
echo "  kubectl logs -n $NAMESPACE deployment/research-agent-pool --tail=20 | grep -i 'client initialized'"
echo ""

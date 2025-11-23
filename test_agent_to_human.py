#!/usr/bin/env python3
"""
Test script to simulate an agent sending messages to humans via Human Proxy
This demonstrates the actual workflow: Agent -> Human Proxy -> Human Operator
"""

import requests
import json
import time

def send_agent_message():
    """Send a message from an agent to human operators"""
    print("=" * 70)
    print("Testing Agent -> Human Message Flow")
    print("=" * 70)
    print()
    
    # Human Proxy endpoint
    url = "http://localhost:8004/api/message/send"
    
    # Message from agent
    data = {
        "agent_id": "test-agent-123",
        "agent_name": "TestAgent",
        "content": "Hello! This is a test message from an AI agent. Can you see this in the Web UI?",
        "metadata": {
            "test": True,
            "timestamp": time.time()
        }
    }
    
    print(f"Sending message to Human Proxy...")
    print(f"URL: {url}")
    print(f"Agent: {data['agent_name']}")
    print(f"Content: {data['content']}")
    print()
    
    try:
        response = requests.post(url, json=data, timeout=5)
        
        if response.status_code == 200:
            result = response.json()
            print("✓ Message sent successfully!")
            print(f"Message ID: {result.get('message_id')}")
            print(f"Status: {result.get('status')}")
            print()
            print("Now check the Web UI at http://localhost:3000")
            print("You should see this message appear in the chat area!")
            return True
        else:
            print(f"✗ Failed to send message")
            print(f"Status: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def send_approval_request():
    """Send an approval request from an agent to human operators"""
    print()
    print("=" * 70)
    print("Testing Agent -> Human Approval Request")
    print("=" * 70)
    print()
    
    url = "http://localhost:8004/api/approval/request"
    
    data = {
        "request_id": f"approval-{int(time.time())}",
        "agent_id": "test-agent-123",
        "agent_name": "TestAgent",
        "action": "Execute expensive API call",
        "context": {
            "api": "OpenAI GPT-4",
            "estimated_tokens": 5000,
            "purpose": "Generate detailed report"
        },
        "estimated_cost": 2.50,
        "timeout_seconds": 300
    }
    
    print(f"Sending approval request to Human Proxy...")
    print(f"URL: {url}")
    print(f"Agent: {data['agent_name']}")
    print(f"Action: {data['action']}")
    print(f"Estimated Cost: ${data['estimated_cost']}")
    print()
    
    try:
        response = requests.post(url, json=data, timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            print("✓ Approval request sent successfully!")
            print(f"Request ID: {result.get('request_id')}")
            print(f"Approved: {result.get('approved')}")
            print(f"Feedback: {result.get('feedback')}")
            print()
            print("Check the Web UI - you should see an approval request!")
            return True
        else:
            print(f"✗ Failed to send approval request")
            print(f"Status: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def main():
    print()
    print("This script simulates an AI agent sending messages to human operators")
    print("Make sure:")
    print("1. Services are running (podman-compose up)")
    print("2. Web UI is open at http://localhost:3000")
    print("3. You're connected to the WebSocket (green indicator)")
    print()
    input("Press Enter to continue...")
    print()
    
    # Test 1: Send a simple message
    success1 = send_agent_message()
    
    if success1:
        print()
        print("Waiting 3 seconds before sending approval request...")
        time.sleep(3)
        
        # Test 2: Send an approval request
        success2 = send_approval_request()
        
        if success2:
            print()
            print("=" * 70)
            print("✓ All tests completed!")
            print("=" * 70)
            print()
            print("What you should see in the Web UI:")
            print("1. A message from 'TestAgent' saying hello")
            print("2. An approval request with Approve/Reject buttons")
            print("3. Click Approve or Reject to respond")
            print()
            return True
    
    return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)

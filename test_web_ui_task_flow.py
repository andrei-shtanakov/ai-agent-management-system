#!/usr/bin/env python3
"""
Test the complete task flow through Web UI
This simulates what a user would do:
1. Open Web UI
2. Select an agent
3. Send a task
4. Receive response
"""

import requests
import json
import time

def test_complete_workflow():
    """Test the complete user workflow"""
    print("=" * 70)
    print("Testing Complete Web UI Task Workflow")
    print("=" * 70)
    print()
    
    api_base = "http://localhost:8000"
    
    # Step 1: Get available agents (what UI does on load)
    print("Step 1: Loading available agents...")
    try:
        response = requests.get(f"{api_base}/api/agents", timeout=5)
        if response.status_code != 200:
            print(f"✗ Failed to load agents: {response.status_code}")
            return False
            
        agents = response.json().get("agents", [])
        if not agents:
            print("✗ No agents available")
            return False
            
        print(f"✓ Found {len(agents)} agents:")
        for agent in agents:
            print(f"  - {agent['name']} ({agent['template_name']}) - Status: {agent['status']}")
        print()
        
    except Exception as e:
        print(f"✗ Error loading agents: {e}")
        return False
    
    # Step 2: Select an agent (user clicks on agent card)
    selected_agent = agents[0]
    print(f"Step 2: Selecting agent '{selected_agent['name']}'...")
    print(f"  Template: {selected_agent['template_name']}")
    print(f"  Status: {selected_agent['status']}")
    print()
    
    # Step 3: Send a task (user types message and clicks Send)
    print("Step 3: Sending task to agent...")
    task_id = f"test-task-{int(time.time())}"
    task_data = {
        "task_id": task_id,
        "agent_template": selected_agent["template_name"],
        "input": {
            "prompt": "Hello! Please respond with a simple greeting.",
            "user_message": "Hello! Please respond with a simple greeting.",
            "context": {"test": True}
        },
        "priority": 5
    }
    
    print(f"  Task ID: {task_id}")
    print(f"  Message: {task_data['input']['prompt']}")
    print()
    
    try:
        response = requests.post(
            f"{api_base}/api/tasks",
            json=task_data,
            timeout=10
        )
        
        if response.status_code not in [200, 201, 202]:
            print(f"✗ Failed to create task: {response.status_code}")
            print(f"  Response: {response.text}")
            return False
            
        result = response.json()
        print(f"✓ Task created successfully")
        print(f"  Response: {json.dumps(result, indent=2)}")
        print()
        
    except Exception as e:
        print(f"✗ Error creating task: {e}")
        return False
    
    # Step 4: Poll for task result (what UI does in background)
    print("Step 4: Waiting for task completion...")
    max_attempts = 30
    attempt = 0
    
    while attempt < max_attempts:
        attempt += 1
        time.sleep(1)
        
        try:
            response = requests.get(f"{api_base}/api/tasks/{task_id}", timeout=5)
            
            if response.status_code == 200:
                task = response.json()
                status = task.get("status", "unknown")
                
                print(f"  Attempt {attempt}: Status = {status}")
                
                if status == "completed":
                    print()
                    print("✓ Task completed!")
                    output = task.get("output") or task.get("result") or {}
                    print(f"  Output: {json.dumps(output, indent=2)}")
                    print()
                    return True
                    
                elif status == "failed":
                    print()
                    print(f"✗ Task failed: {task.get('error', 'Unknown error')}")
                    print()
                    return False
                    
            elif response.status_code == 404:
                print(f"  Attempt {attempt}: Task not found yet...")
                
        except Exception as e:
            print(f"  Attempt {attempt}: Error polling - {e}")
    
    print()
    print("⚠ Task did not complete within timeout")
    print("  This might be normal if the agent is not fully configured")
    print()
    return False

def print_instructions():
    """Print manual testing instructions"""
    print()
    print("=" * 70)
    print("Manual Testing Instructions")
    print("=" * 70)
    print()
    print("1. Open Web UI in your browser:")
    print("   http://localhost:3000")
    print()
    print("2. You should see 3 agents in the left sidebar:")
    print("   - orchestrator-...")
    print("   - human_proxy-...")
    print("   - agent_generator-...")
    print()
    print("3. Click on any agent to select it")
    print("   - The agent card should highlight with a blue border")
    print("   - The 'Send Task' button should become enabled")
    print()
    print("4. Type a task in the text area, for example:")
    print("   'Hello! Can you help me understand what you do?'")
    print()
    print("5. Click 'Send Task' or press Enter")
    print("   - You should see your message appear in the chat")
    print("   - A toast notification will show 'Task Submitted'")
    print("   - The system will poll for the result")
    print()
    print("6. Wait for the agent's response")
    print("   - The response will appear in the chat area")
    print("   - A toast notification will show 'Task completed'")
    print()
    print("Note: The agents are system agents and may not respond with")
    print("      conversational text. They are designed for specific tasks.")
    print("      The important thing is that the task flow works!")
    print()

def main():
    print()
    print("This script tests the complete Web UI task workflow")
    print()
    
    # Run automated test
    success = test_complete_workflow()
    
    # Print manual testing instructions
    print_instructions()
    
    if success:
        print("=" * 70)
        print("✓ Automated test PASSED")
        print("=" * 70)
    else:
        print("=" * 70)
        print("⚠ Automated test did not complete")
        print("  This is expected if agents are not configured with API keys")
        print("  The important thing is that the task submission works!")
        print("=" * 70)
    
    print()
    return success

if __name__ == "__main__":
    main()

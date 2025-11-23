#!/usr/bin/env python3
"""
Test script to verify Web UI functionality
Tests Requirements 8.1-8.5
"""

import requests
import json
import time
import websocket
import threading
from datetime import datetime

class WebUITester:
    def __init__(self):
        self.api_base = "http://localhost:8000"
        self.ws_url = "ws://localhost:8004/ws/test-client-" + str(int(time.time()))
        self.results = []
        
    def log(self, test_name, passed, message=""):
        status = "✓ PASS" if passed else "✗ FAIL"
        result = f"{status}: {test_name}"
        if message:
            result += f" - {message}"
        print(result)
        self.results.append({
            "test": test_name,
            "passed": passed,
            "message": message,
            "timestamp": datetime.now().isoformat()
        })
        
    def test_web_ui_accessible(self):
        """Test 8.1: Web UI is accessible"""
        try:
            response = requests.get("http://localhost:3000", timeout=5)
            passed = response.status_code == 200
            self.log("Web UI Accessible (http://localhost:3000)", passed, 
                    f"Status: {response.status_code}")
            return passed
        except Exception as e:
            self.log("Web UI Accessible", False, str(e))
            return False
            
    def test_agents_list_display(self):
        """Test 8.1: UI can fetch and display active agents"""
        try:
            response = requests.get(f"{self.api_base}/api/agents", timeout=5)
            if response.status_code != 200:
                self.log("Agents List API", False, f"Status: {response.status_code}")
                return False
                
            data = response.json()
            agents = data.get("agents", [])
            
            if len(agents) == 0:
                self.log("Agents List Display", False, "No agents found")
                return False
                
            self.log("Agents List Display", True, 
                    f"Found {len(agents)} agents: {', '.join([a['name'] for a in agents])}")
            return True
        except Exception as e:
            self.log("Agents List Display", False, str(e))
            return False
            
    def test_task_submission(self):
        """Test 8.2: UI can submit tasks"""
        try:
            # Get available templates
            response = requests.get(f"{self.api_base}/api/templates", timeout=5)
            templates = response.json().get("templates", [])
            
            if not templates:
                self.log("Task Submission", False, "No templates available")
                return False
            
            # Use first available template
            template_name = templates[0]["name"]
            
            # Submit a simple task with correct format
            task_data = {
                "task_id": f"test-task-{int(time.time())}",
                "agent_template": template_name,
                "input": {
                    "prompt": "Test task from Web UI verification",
                    "test": True
                },
                "priority": 1
            }
            
            response = requests.post(
                f"{self.api_base}/api/tasks",
                json=task_data,
                timeout=10
            )
            
            if response.status_code in [200, 201, 202]:
                result = response.json()
                task_id = result.get("task_id") or result.get("id")
                self.log("Task Submission", True, f"Task submitted: {task_id}")
                return True
            else:
                self.log("Task Submission", False, 
                        f"Status: {response.status_code}, Response: {response.text[:200]}")
                return False
                
        except Exception as e:
            self.log("Task Submission", False, str(e))
            return False
            
    def test_websocket_connection(self):
        """Test 8.2, 8.4: WebSocket connection for real-time updates"""
        try:
            ws = websocket.create_connection(self.ws_url, timeout=5)
            
            # Send a ping
            ws.send(json.dumps({"type": "ping"}))
            
            # Wait for response
            ws.settimeout(5)
            response = ws.recv()
            data = json.loads(response)
            
            ws.close()
            
            # Check if we got acknowledgment or pong
            if data.get("type") in ["acknowledgment", "pong"]:
                self.log("WebSocket Connection", True, "Connected and received response")
                return True
            else:
                self.log("WebSocket Connection", True, 
                        f"Connected but unexpected response: {data.get('type')}")
                return True
                
        except Exception as e:
            self.log("WebSocket Connection", False, str(e))
            return False
            
    def test_approval_workflow_structure(self):
        """Test 8.3: Approval workflow structure exists"""
        try:
            # Check if the HTML contains approval-related elements
            response = requests.get("http://localhost:3000", timeout=5)
            html = response.text
            
            checks = [
                ("approval-request class", "approval-request" in html),
                ("approval buttons", "btn-approve" in html and "btn-reject" in html),
                ("approval handler", "handleApproval" in html),
                ("approval_response type", "approval_response" in html)
            ]
            
            all_passed = all(check[1] for check in checks)
            failed = [check[0] for check in checks if not check[1]]
            
            if all_passed:
                self.log("Approval Workflow Structure", True, "All approval elements present")
            else:
                self.log("Approval Workflow Structure", False, 
                        f"Missing: {', '.join(failed)}")
                
            return all_passed
            
        except Exception as e:
            self.log("Approval Workflow Structure", False, str(e))
            return False
            
    def test_error_handling_structure(self):
        """Test 8.5: Error handling exists in UI"""
        try:
            response = requests.get("http://localhost:3000", timeout=5)
            html = response.text
            
            checks = [
                ("Toast notifications", "ToastManager" in html),
                ("Error toast method", "toast.error" in html),
                ("Error banner", "error-banner" in html),
                ("Try-catch blocks", "catch (error)" in html or "catch(error)" in html),
                ("Connection error handling", "Connection Error" in html or "connection error" in html.lower())
            ]
            
            all_passed = all(check[1] for check in checks)
            failed = [check[0] for check in checks if not check[1]]
            
            if all_passed:
                self.log("Error Handling Structure", True, "All error handling elements present")
            else:
                self.log("Error Handling Structure", False, 
                        f"Missing: {', '.join(failed)}")
                
            return all_passed
            
        except Exception as e:
            self.log("Error Handling Structure", False, str(e))
            return False
            
    def test_real_time_status_structure(self):
        """Test 8.2: Real-time status display structure"""
        try:
            response = requests.get("http://localhost:3000", timeout=5)
            html = response.text
            
            checks = [
                ("Connection status indicator", "status-indicator" in html),
                ("Message handling", "handleMessage" in html),
                ("Agent message display", "addAgentMessage" in html),
                ("WebSocket message parsing", "JSON.parse" in html),
                ("Real-time updates", "agent_message" in html)
            ]
            
            all_passed = all(check[1] for check in checks)
            failed = [check[0] for check in checks if not check[1]]
            
            if all_passed:
                self.log("Real-time Status Structure", True, "All real-time elements present")
            else:
                self.log("Real-time Status Structure", False, 
                        f"Missing: {', '.join(failed)}")
                
            return all_passed
            
        except Exception as e:
            self.log("Real-time Status Structure", False, str(e))
            return False
            
    def run_all_tests(self):
        """Run all Web UI tests"""
        print("=" * 70)
        print("Web UI Functionality Test - Requirements 8.1-8.5")
        print("=" * 70)
        print()
        
        tests = [
            ("8.1 - Web UI Accessible", self.test_web_ui_accessible),
            ("8.1 - Agents List Display", self.test_agents_list_display),
            ("8.2 - Task Submission", self.test_task_submission),
            ("8.2 - WebSocket Connection", self.test_websocket_connection),
            ("8.2 - Real-time Status Structure", self.test_real_time_status_structure),
            ("8.3 - Approval Workflow Structure", self.test_approval_workflow_structure),
            ("8.5 - Error Handling Structure", self.test_error_handling_structure),
        ]
        
        for test_name, test_func in tests:
            print(f"\nRunning: {test_name}")
            test_func()
            time.sleep(0.5)
            
        print("\n" + "=" * 70)
        print("Test Summary")
        print("=" * 70)
        
        passed = sum(1 for r in self.results if r["passed"])
        total = len(self.results)
        
        print(f"\nTotal: {passed}/{total} tests passed")
        
        if passed == total:
            print("\n✓ All Web UI tests PASSED!")
            print("\nManual verification steps:")
            print("1. Open http://localhost:3000 in your browser")
            print("2. Verify you see 3 active agents in the sidebar")
            print("3. Click on an agent to select it")
            print("4. Type a message and click Send")
            print("5. Check that the connection status shows 'Connected'")
            return True
        else:
            print(f"\n✗ {total - passed} test(s) FAILED")
            print("\nFailed tests:")
            for r in self.results:
                if not r["passed"]:
                    print(f"  - {r['test']}: {r['message']}")
            return False
            
        print()

if __name__ == "__main__":
    tester = WebUITester()
    success = tester.run_all_tests()
    exit(0 if success else 1)

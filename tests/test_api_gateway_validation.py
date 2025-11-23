"""
Tests for API Gateway input validation
"""

import pytest
from fastapi.testclient import TestClient
from src.api_gateway.service import (
    app,
    validate_file_path,
    validate_file_type,
    validate_collection_name,
    MAX_FILE_SIZE
)


client = TestClient(app)


class TestFilePathValidation:
    """Test file path validation"""
    
    def test_valid_relative_path(self):
        """Valid relative paths should pass"""
        assert validate_file_path("documents/file.pdf") == "documents/file.pdf"
        assert validate_file_path("data/docs/test.txt") == "data/docs/test.txt"
    
    def test_directory_traversal_rejected(self):
        """Directory traversal attempts should be rejected"""
        with pytest.raises(ValueError, match="forbidden pattern"):
            validate_file_path("../etc/passwd")
        
        with pytest.raises(ValueError, match="forbidden pattern"):
            validate_file_path("docs/../../secrets")
        
        with pytest.raises(ValueError, match="forbidden pattern"):
            validate_file_path("~/.ssh/id_rsa")
    
    def test_absolute_path_rejected(self):
        """Absolute paths should be rejected"""
        with pytest.raises(ValueError, match="must be relative"):
            validate_file_path("/etc/passwd")
        
        with pytest.raises(ValueError, match="must be relative"):
            validate_file_path("/var/log/system.log")
    
    def test_empty_path_rejected(self):
        """Empty paths should be rejected"""
        with pytest.raises(ValueError, match="cannot be empty"):
            validate_file_path("")
    
    def test_null_byte_rejected(self):
        """Null bytes should be rejected"""
        with pytest.raises(ValueError, match="forbidden pattern"):
            validate_file_path("file\x00.txt")


class TestFileTypeValidation:
    """Test file type validation"""
    
    def test_allowed_file_types(self):
        """Allowed file types should pass"""
        assert validate_file_type("document.pdf") == "document.pdf"
        assert validate_file_type("notes.txt") == "notes.txt"
        assert validate_file_type("readme.md") == "readme.md"
        assert validate_file_type("report.docx") == "report.docx"
        assert validate_file_type("data.json") == "data.json"
    
    def test_disallowed_file_types(self):
        """Disallowed file types should be rejected"""
        with pytest.raises(ValueError, match="not allowed"):
            validate_file_type("script.exe")
        
        with pytest.raises(ValueError, match="not allowed"):
            validate_file_type("malware.sh")
        
        with pytest.raises(ValueError, match="not allowed"):
            validate_file_type("code.py")
    
    def test_case_insensitive(self):
        """File type validation should be case insensitive"""
        assert validate_file_type("document.PDF") == "document.PDF"
        assert validate_file_type("notes.TXT") == "notes.TXT"
    
    def test_empty_filename_rejected(self):
        """Empty filename should be rejected"""
        with pytest.raises(ValueError, match="cannot be empty"):
            validate_file_type("")


class TestCollectionNameValidation:
    """Test collection name validation"""
    
    def test_valid_collection_names(self):
        """Valid collection names should pass"""
        assert validate_collection_name("default") == "default"
        assert validate_collection_name("my-collection") == "my-collection"
        assert validate_collection_name("test_data_123") == "test_data_123"
    
    def test_invalid_characters_rejected(self):
        """Collection names with invalid characters should be rejected"""
        with pytest.raises(ValueError, match="can only contain"):
            validate_collection_name("my collection")
        
        with pytest.raises(ValueError, match="can only contain"):
            validate_collection_name("test@collection")
        
        with pytest.raises(ValueError, match="can only contain"):
            validate_collection_name("data/collection")
    
    def test_empty_name_rejected(self):
        """Empty collection name should be rejected"""
        with pytest.raises(ValueError, match="cannot be empty"):
            validate_collection_name("")
    
    def test_too_long_rejected(self):
        """Collection names that are too long should be rejected"""
        long_name = "a" * 101
        with pytest.raises(ValueError, match="too long"):
            validate_collection_name(long_name)


class TestTaskRequestValidation:
    """Test TaskRequest model validation"""
    
    def test_valid_task_request(self):
        """Valid task request should be accepted"""
        response = client.post(
            "/api/tasks",
            json={
                "task_id": "task-123",
                "agent_template": "researcher",
                "input": {"query": "test"},
                "priority": 5
            }
        )
        # Will fail to connect to orchestrator, but validation should pass
        assert response.status_code in [200, 500]
    
    def test_invalid_task_id_rejected(self):
        """Invalid task_id should be rejected"""
        response = client.post(
            "/api/tasks",
            json={
                "task_id": "",
                "agent_template": "researcher",
                "input": {"query": "test"}
            }
        )
        assert response.status_code == 400
    
    def test_invalid_priority_rejected(self):
        """Priority outside valid range should be rejected"""
        response = client.post(
            "/api/tasks",
            json={
                "task_id": "task-123",
                "agent_template": "researcher",
                "input": {"query": "test"},
                "priority": 15
            }
        )
        assert response.status_code == 400
    
    def test_invalid_agent_template_name(self):
        """Agent template with invalid characters should be rejected"""
        response = client.post(
            "/api/tasks",
            json={
                "task_id": "task-123",
                "agent_template": "researcher@invalid",
                "input": {"query": "test"}
            }
        )
        assert response.status_code == 400


class TestRAGSearchValidation:
    """Test RAG search request validation"""
    
    def test_valid_search_request(self):
        """Valid search request should be accepted"""
        response = client.post(
            "/api/rag/search",
            json={
                "query": "test query",
                "collection": "default",
                "top_k": 5
            }
        )
        # Will fail to connect to RAG service, but validation should pass
        assert response.status_code in [200, 500]
    
    def test_empty_query_rejected(self):
        """Empty query should be rejected"""
        response = client.post(
            "/api/rag/search",
            json={
                "query": "",
                "collection": "default"
            }
        )
        assert response.status_code == 400
    
    def test_invalid_top_k_rejected(self):
        """top_k outside valid range should be rejected"""
        response = client.post(
            "/api/rag/search",
            json={
                "query": "test",
                "collection": "default",
                "top_k": 200
            }
        )
        assert response.status_code == 400
    
    def test_invalid_collection_name(self):
        """Invalid collection name should be rejected"""
        response = client.post(
            "/api/rag/search",
            json={
                "query": "test",
                "collection": "my collection"
            }
        )
        assert response.status_code == 400


class TestRAGIndexValidation:
    """Test RAG index request validation"""
    
    def test_directory_traversal_in_path_rejected(self):
        """Directory traversal in documents_path should be rejected"""
        response = client.post(
            "/api/rag/index",
            json={
                "collection": "default",
                "documents_path": "../../../etc/passwd"
            }
        )
        assert response.status_code == 400
    
    def test_absolute_path_rejected(self):
        """Absolute path should be rejected"""
        response = client.post(
            "/api/rag/index",
            json={
                "collection": "default",
                "documents_path": "/etc/passwd"
            }
        )
        assert response.status_code == 400


class TestAgentIdValidation:
    """Test agent_id path parameter validation"""
    
    def test_invalid_agent_id_rejected(self):
        """Invalid agent_id should be rejected"""
        response = client.get("/api/agents/invalid@agent")
        assert response.status_code == 400
        
        response = client.post("/api/agents/invalid agent/stop")
        assert response.status_code == 400


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

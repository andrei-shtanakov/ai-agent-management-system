# API Gateway Input Validation

## Overview

This document describes the comprehensive input validation implemented in the API Gateway to enhance security and prevent malicious data from entering the system.

## Validation Features

### 1. File Path Validation

**Function:** `validate_file_path(path: str)`

Prevents directory traversal attacks by:
- Rejecting paths containing `..`, `~`, `//`, `\\`, or null bytes
- Rejecting absolute paths (must be relative)
- Normalizing paths and checking they don't escape allowed directories

**Examples:**
```python
# Valid
validate_file_path("documents/file.pdf")  # ✓
validate_file_path("data/docs/test.txt")  # ✓

# Invalid
validate_file_path("../etc/passwd")       # ✗ Directory traversal
validate_file_path("/etc/passwd")         # ✗ Absolute path
validate_file_path("~/.ssh/id_rsa")       # ✗ Home directory
```

### 2. File Type Validation

**Function:** `validate_file_type(filename: str)`

Restricts file uploads to allowed types:
- **Allowed:** pdf, txt, md, markdown, docx, doc, json, yaml, yml, csv, html, htm
- Case-insensitive validation
- Rejects potentially dangerous file types (exe, sh, py, etc.)

**Examples:**
```python
# Valid
validate_file_type("document.pdf")   # ✓
validate_file_type("notes.TXT")      # ✓ (case insensitive)

# Invalid
validate_file_type("script.exe")     # ✗ Executable
validate_file_type("malware.sh")     # ✗ Shell script
```

### 3. File Size Validation

**Limit:** 100MB per file

Implemented in the `/api/rag/upload` endpoint:
```python
if len(content) > MAX_FILE_SIZE:
    raise HTTPException(status_code=413, detail="File too large")
```

### 4. Collection Name Validation

**Function:** `validate_collection_name(name: str)`

Ensures collection names are safe:
- Only alphanumeric characters, underscores, and hyphens
- Maximum 100 characters
- No spaces or special characters

**Examples:**
```python
# Valid
validate_collection_name("default")           # ✓
validate_collection_name("my-collection")     # ✓
validate_collection_name("test_data_123")     # ✓

# Invalid
validate_collection_name("my collection")     # ✗ Contains space
validate_collection_name("test@collection")   # ✗ Special character
```

## Pydantic Models with Validation

### TaskRequest

```python
class TaskRequest(BaseModel):
    task_id: str = Field(min_length=1, max_length=255)
    agent_template: str = Field(min_length=1, max_length=100)
    input: Dict[str, Any]
    priority: int = Field(0, ge=0, le=10)
```

**Validations:**
- Task ID: 1-255 characters
- Agent template: 1-100 characters, alphanumeric + underscore/hyphen only
- Input data: Max 10,000 characters when serialized
- Priority: 0-10 range

### ConcurrentTaskRequest

```python
class ConcurrentTaskRequest(BaseModel):
    task_id: str = Field(min_length=1, max_length=255)
    agent_templates: List[str] = Field(min_length=1, max_length=10)
    input: Dict[str, Any]
    evaluation_strategy: str = Field(pattern=r'^(best_of|consensus|majority_vote)$')
    timeout: int = Field(300, ge=10, le=3600)
```

**Validations:**
- 1-10 agent templates
- Evaluation strategy: must be one of `best_of`, `consensus`, `majority_vote`
- Timeout: 10-3600 seconds

### RAGSearchRequest

```python
class RAGSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=10000)
    collection: str = Field("default", min_length=1, max_length=100)
    top_k: int = Field(5, ge=1, le=100)
```

**Validations:**
- Query: 1-10,000 characters
- Collection: validated name format
- Top K: 1-100 results

### RAGIndexRequest

```python
class RAGIndexRequest(BaseModel):
    collection: str = Field(min_length=1, max_length=100)
    documents_path: str = Field(min_length=1, max_length=500)
```

**Validations:**
- Collection: validated name format
- Documents path: validated for directory traversal

## Path Parameter Validation

All path parameters (agent_id, task_id) are validated:
- Alphanumeric characters, underscores, and hyphens only
- Maximum length enforced
- Invalid formats return 400 Bad Request

## Error Handling

### Custom Exception Handlers

1. **RequestValidationError Handler**
   - Returns 400 with detailed field-level errors
   - User-friendly error messages

2. **ValidationError Handler**
   - Catches Pydantic validation errors
   - Returns structured error response

**Example Error Response:**
```json
{
  "error": "Validation error",
  "details": [
    "task_id: ensure this value has at least 1 characters",
    "priority: ensure this value is less than or equal to 10"
  ],
  "status_code": 400
}
```

## Security Benefits

1. **Directory Traversal Prevention:** Blocks attempts to access files outside allowed directories
2. **File Type Restriction:** Prevents upload of executable or dangerous files
3. **Size Limits:** Prevents DoS attacks via large file uploads
4. **Input Sanitization:** Validates all user input before processing
5. **SQL Injection Prevention:** Pydantic models prevent malformed data
6. **XSS Prevention:** Input validation reduces attack surface

## Testing

Comprehensive test suite in `tests/test_api_gateway_validation.py`:
- 24 test cases covering all validation scenarios
- Tests for valid and invalid inputs
- Edge case testing (empty strings, special characters, etc.)

**Run tests:**
```bash
pytest tests/test_api_gateway_validation.py -v
```

## Configuration

Validation constants in `src/api_gateway/service.py`:
```python
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB
ALLOWED_FILE_TYPES = {'pdf', 'txt', 'md', 'docx', ...}
MAX_STRING_LENGTH = 10000
MAX_TASK_ID_LENGTH = 255
MAX_COLLECTION_NAME_LENGTH = 100
MAX_AGENT_NAME_LENGTH = 100
```

## Requirements Satisfied

✅ **Requirement 5.3:** Input validation prevents malicious data
- Pydantic models for all request bodies
- File path validation (directory traversal prevention)
- File size validation (max 100MB)
- File type validation (whitelist approach)

## Future Enhancements

1. Rate limiting per endpoint
2. Content-based file validation (not just extension)
3. Advanced sanitization for HTML/markdown content
4. IP-based access control
5. Request signature verification

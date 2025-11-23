"""
Tests for Document Processor
"""

import pytest
from pathlib import Path
import tempfile
from src.rag_service.document_processor import DocumentProcessor, ProcessedDocument


@pytest.fixture
def processor():
    """Create document processor instance"""
    return DocumentProcessor()


@pytest.fixture
def temp_txt_file():
    """Create temporary text file"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
        f.write("This is a test document.\nIt has multiple lines.\nAnd some content.")
        temp_path = f.name
    
    yield temp_path
    
    # Cleanup
    Path(temp_path).unlink(missing_ok=True)


@pytest.fixture
def temp_md_file():
    """Create temporary markdown file"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
        f.write("# Test Document\n\nThis is a **markdown** document.\n\n## Section 1\n\nSome content here.")
        temp_path = f.name
    
    yield temp_path
    
    # Cleanup
    Path(temp_path).unlink(missing_ok=True)


def test_processor_initialization(processor):
    """Test that processor initializes correctly"""
    assert processor is not None
    assert processor.SUPPORTED_FORMATS == {'.pdf', '.txt', '.md', '.docx'}


def test_is_supported(processor):
    """Test file format support checking"""
    assert processor.is_supported("test.txt") is True
    assert processor.is_supported("test.pdf") is True
    assert processor.is_supported("test.md") is True
    assert processor.is_supported("test.docx") is True
    assert processor.is_supported("test.jpg") is False
    assert processor.is_supported("test.html") is False


def test_get_file_type(processor):
    """Test file type detection"""
    assert processor.get_file_type("test.txt") == "txt"
    assert processor.get_file_type("test.pdf") == "pdf"
    assert processor.get_file_type("test.md") == "markdown"
    assert processor.get_file_type("test.docx") == "docx"
    assert processor.get_file_type("test.jpg") is None


def test_process_txt_file(processor, temp_txt_file):
    """Test processing of text file"""
    result = processor.process_document(temp_txt_file)
    
    assert isinstance(result, ProcessedDocument)
    assert result.file_type == "txt"
    assert "test document" in result.text.lower()
    assert result.word_count > 0
    assert result.char_count > 0
    assert result.metadata["file_type"] == "txt"
    assert "processed_at" in result.metadata


def test_process_md_file(processor, temp_md_file):
    """Test processing of markdown file"""
    result = processor.process_document(temp_md_file)
    
    assert isinstance(result, ProcessedDocument)
    assert result.file_type == "markdown"
    assert "Test Document" in result.text
    assert "markdown" in result.text.lower()
    assert result.word_count > 0
    assert result.char_count > 0
    assert result.metadata["file_type"] == "markdown"
    assert result.metadata.get("title") == "Test Document"


def test_process_nonexistent_file(processor):
    """Test processing of non-existent file raises error"""
    with pytest.raises(FileNotFoundError):
        processor.process_document("/nonexistent/file.txt")


def test_process_unsupported_format(processor):
    """Test processing of unsupported format raises error"""
    with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as f:
        temp_path = f.name
    
    try:
        with pytest.raises(ValueError, match="Unsupported file format"):
            processor.process_document(temp_path)
    finally:
        Path(temp_path).unlink(missing_ok=True)


def test_processed_document_structure(processor, temp_txt_file):
    """Test that ProcessedDocument has correct structure"""
    result = processor.process_document(temp_txt_file)
    
    # Check all required fields
    assert hasattr(result, 'filename')
    assert hasattr(result, 'file_type')
    assert hasattr(result, 'text')
    assert hasattr(result, 'metadata')
    assert hasattr(result, 'word_count')
    assert hasattr(result, 'char_count')
    
    # Check types
    assert isinstance(result.filename, str)
    assert isinstance(result.file_type, str)
    assert isinstance(result.text, str)
    assert isinstance(result.metadata, dict)
    assert isinstance(result.word_count, int)
    assert isinstance(result.char_count, int)

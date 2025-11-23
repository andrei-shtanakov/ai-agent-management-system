"""
Document Processor for RAG Service
Handles extraction of text and metadata from various document formats
"""

import logging
from typing import Dict, List, Optional
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime, timezone
import mimetypes

logger = logging.getLogger(__name__)


@dataclass
class ProcessedDocument:
    """Represents a processed document with extracted text and metadata"""
    filename: str
    file_type: str
    text: str
    metadata: Dict
    page_count: Optional[int] = None
    word_count: Optional[int] = None
    char_count: Optional[int] = None


class DocumentProcessor:
    """Process documents of various formats and extract text"""
    
    SUPPORTED_FORMATS = {'.pdf', '.txt', '.md', '.docx'}
    
    def __init__(self):
        """Initialize document processor"""
        logger.info("Document processor initialized")
    
    def process_document(self, file_path: str) -> ProcessedDocument:
        """
        Process a document and extract text and metadata
        
        Args:
            file_path: Path to the document file
            
        Returns:
            ProcessedDocument with extracted text and metadata
            
        Raises:
            ValueError: If file format is not supported
            FileNotFoundError: If file does not exist
        """
        path = Path(file_path)
        
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        file_extension = path.suffix.lower()
        
        if file_extension not in self.SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported file format: {file_extension}. "
                f"Supported formats: {', '.join(self.SUPPORTED_FORMATS)}"
            )
        
        logger.info(f"Processing document: {path.name} (type: {file_extension})")
        
        # Route to appropriate processor
        if file_extension == '.pdf':
            return self._process_pdf(path)
        elif file_extension == '.txt':
            return self._process_txt(path)
        elif file_extension == '.md':
            return self._process_md(path)
        elif file_extension == '.docx':
            return self._process_docx(path)
        else:
            raise ValueError(f"Unsupported file format: {file_extension}")
    
    def _process_pdf(self, path: Path) -> ProcessedDocument:
        """
        Process PDF document
        
        Args:
            path: Path to PDF file
            
        Returns:
            ProcessedDocument with extracted text
        """
        try:
            from pypdf import PdfReader
        except ImportError:
            raise ImportError(
                "pypdf is required for PDF processing. "
                "Install it with: pip install pypdf"
            )
        
        try:
            reader = PdfReader(str(path))
            
            # Extract text from all pages
            text_parts = []
            for page_num, page in enumerate(reader.pages, 1):
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
            
            full_text = "\n\n".join(text_parts)
            
            # Extract metadata
            metadata = {
                "source": str(path),
                "file_type": "pdf",
                "processed_at": datetime.now(timezone.utc).isoformat(),
            }
            
            # Add PDF metadata if available
            if reader.metadata:
                if reader.metadata.title:
                    metadata["title"] = reader.metadata.title
                if reader.metadata.author:
                    metadata["author"] = reader.metadata.author
                if reader.metadata.subject:
                    metadata["subject"] = reader.metadata.subject
                if reader.metadata.creator:
                    metadata["creator"] = reader.metadata.creator
            
            word_count = len(full_text.split())
            char_count = len(full_text)
            
            logger.info(
                f"Processed PDF: {path.name} - "
                f"{len(reader.pages)} pages, {word_count} words"
            )
            
            return ProcessedDocument(
                filename=path.name,
                file_type="pdf",
                text=full_text,
                metadata=metadata,
                page_count=len(reader.pages),
                word_count=word_count,
                char_count=char_count
            )
            
        except Exception as e:
            logger.error(f"Failed to process PDF {path.name}: {e}")
            raise
    
    def _process_txt(self, path: Path) -> ProcessedDocument:
        """
        Process plain text document
        
        Args:
            path: Path to TXT file
            
        Returns:
            ProcessedDocument with extracted text
        """
        try:
            # Try UTF-8 first, fallback to latin-1
            try:
                text = path.read_text(encoding='utf-8')
            except UnicodeDecodeError:
                logger.warning(f"UTF-8 decode failed for {path.name}, trying latin-1")
                text = path.read_text(encoding='latin-1')
            
            metadata = {
                "source": str(path),
                "file_type": "txt",
                "processed_at": datetime.now(timezone.utc).isoformat(),
                "encoding": "utf-8"
            }
            
            word_count = len(text.split())
            char_count = len(text)
            
            logger.info(
                f"Processed TXT: {path.name} - {word_count} words"
            )
            
            return ProcessedDocument(
                filename=path.name,
                file_type="txt",
                text=text,
                metadata=metadata,
                word_count=word_count,
                char_count=char_count
            )
            
        except Exception as e:
            logger.error(f"Failed to process TXT {path.name}: {e}")
            raise
    
    def _process_md(self, path: Path) -> ProcessedDocument:
        """
        Process Markdown document
        
        Args:
            path: Path to MD file
            
        Returns:
            ProcessedDocument with extracted text
        """
        try:
            # Markdown is plain text, so process similarly to TXT
            try:
                text = path.read_text(encoding='utf-8')
            except UnicodeDecodeError:
                logger.warning(f"UTF-8 decode failed for {path.name}, trying latin-1")
                text = path.read_text(encoding='latin-1')
            
            metadata = {
                "source": str(path),
                "file_type": "markdown",
                "processed_at": datetime.now(timezone.utc).isoformat(),
                "encoding": "utf-8"
            }
            
            # Extract title from first heading if present
            lines = text.split('\n')
            for line in lines:
                if line.startswith('# '):
                    metadata["title"] = line[2:].strip()
                    break
            
            word_count = len(text.split())
            char_count = len(text)
            
            logger.info(
                f"Processed MD: {path.name} - {word_count} words"
            )
            
            return ProcessedDocument(
                filename=path.name,
                file_type="markdown",
                text=text,
                metadata=metadata,
                word_count=word_count,
                char_count=char_count
            )
            
        except Exception as e:
            logger.error(f"Failed to process MD {path.name}: {e}")
            raise
    
    def _process_docx(self, path: Path) -> ProcessedDocument:
        """
        Process DOCX document
        
        Args:
            path: Path to DOCX file
            
        Returns:
            ProcessedDocument with extracted text
        """
        try:
            from docx import Document
        except ImportError:
            raise ImportError(
                "python-docx is required for DOCX processing. "
                "Install it with: pip install python-docx"
            )
        
        try:
            doc = Document(str(path))
            
            # Extract text from all paragraphs
            text_parts = []
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_parts.append(paragraph.text)
            
            # Also extract text from tables
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        if cell.text.strip():
                            text_parts.append(cell.text)
            
            full_text = "\n\n".join(text_parts)
            
            # Extract metadata
            metadata = {
                "source": str(path),
                "file_type": "docx",
                "processed_at": datetime.now(timezone.utc).isoformat(),
            }
            
            # Add document properties if available
            core_properties = doc.core_properties
            if core_properties.title:
                metadata["title"] = core_properties.title
            if core_properties.author:
                metadata["author"] = core_properties.author
            if core_properties.subject:
                metadata["subject"] = core_properties.subject
            if core_properties.created:
                metadata["created"] = core_properties.created.isoformat()
            if core_properties.modified:
                metadata["modified"] = core_properties.modified.isoformat()
            
            word_count = len(full_text.split())
            char_count = len(full_text)
            
            logger.info(
                f"Processed DOCX: {path.name} - "
                f"{len(doc.paragraphs)} paragraphs, {word_count} words"
            )
            
            return ProcessedDocument(
                filename=path.name,
                file_type="docx",
                text=full_text,
                metadata=metadata,
                word_count=word_count,
                char_count=char_count
            )
            
        except Exception as e:
            logger.error(f"Failed to process DOCX {path.name}: {e}")
            raise
    
    def is_supported(self, file_path: str) -> bool:
        """
        Check if file format is supported
        
        Args:
            file_path: Path to file
            
        Returns:
            True if format is supported, False otherwise
        """
        path = Path(file_path)
        return path.suffix.lower() in self.SUPPORTED_FORMATS
    
    def get_file_type(self, file_path: str) -> Optional[str]:
        """
        Get file type from path
        
        Args:
            file_path: Path to file
            
        Returns:
            File type string or None if not supported
        """
        path = Path(file_path)
        extension = path.suffix.lower()
        
        if extension not in self.SUPPORTED_FORMATS:
            return None
        
        type_map = {
            '.pdf': 'pdf',
            '.txt': 'txt',
            '.md': 'markdown',
            '.docx': 'docx'
        }
        
        return type_map.get(extension)

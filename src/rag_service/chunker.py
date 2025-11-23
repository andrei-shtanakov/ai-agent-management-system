"""
Text Chunker for RAG Service
Implements various chunking strategies for document processing
"""

import logging
import re
from typing import List, Literal
from dataclasses import dataclass

logger = logging.getLogger(__name__)


ChunkingStrategy = Literal["fixed_size", "sentence", "paragraph"]


@dataclass
class ChunkConfig:
    """Configuration for text chunking"""
    strategy: ChunkingStrategy = "fixed_size"
    chunk_size: int = 512  # Characters for fixed_size, tokens approximation
    overlap: int = 50  # Characters to overlap between chunks
    min_chunk_size: int = 50  # Minimum size for a chunk to be included


class TextChunker:
    """
    Chunk text documents using various strategies
    
    Strategies:
    - fixed_size: Split text into fixed-size chunks with overlap
    - sentence: Split text by sentences, grouping to approximate chunk_size
    - paragraph: Split text by paragraphs, grouping to approximate chunk_size
    """
    
    def __init__(self, config: ChunkConfig = None):
        """
        Initialize text chunker
        
        Args:
            config: Chunking configuration (uses defaults if None)
        """
        self.config = config or ChunkConfig()
        logger.info(
            f"Text chunker initialized with strategy: {self.config.strategy}, "
            f"chunk_size: {self.config.chunk_size}, overlap: {self.config.overlap}"
        )
    
    def chunk_text(self, text: str) -> List[str]:
        """
        Chunk text according to configured strategy
        
        Args:
            text: Text to chunk
            
        Returns:
            List of text chunks
        """
        if not text or not text.strip():
            logger.warning("Empty text provided for chunking")
            return []
        
        logger.debug(f"Chunking text of length {len(text)} with strategy: {self.config.strategy}")
        
        if self.config.strategy == "fixed_size":
            chunks = self._chunk_fixed_size(text)
        elif self.config.strategy == "sentence":
            chunks = self._chunk_by_sentence(text)
        elif self.config.strategy == "paragraph":
            chunks = self._chunk_by_paragraph(text)
        else:
            raise ValueError(f"Unknown chunking strategy: {self.config.strategy}")
        
        # Filter out chunks that are too small
        chunks = [c for c in chunks if len(c.strip()) >= self.config.min_chunk_size]
        
        logger.info(f"Created {len(chunks)} chunks from text")
        return chunks
    
    def _chunk_fixed_size(self, text: str) -> List[str]:
        """
        Split text into fixed-size chunks with overlap
        
        Args:
            text: Text to chunk
            
        Returns:
            List of text chunks
        """
        chunks = []
        text_length = len(text)
        start = 0
        
        while start < text_length:
            # Calculate end position
            end = start + self.config.chunk_size
            
            # If this is not the last chunk and we're in the middle of a word,
            # try to break at a word boundary
            if end < text_length:
                # Look for the last space within the chunk
                chunk_text = text[start:end]
                last_space = chunk_text.rfind(' ')
                
                # If we found a space and it's not too close to the start, use it
                if last_space > self.config.chunk_size * 0.8:
                    end = start + last_space
            
            # Extract chunk
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            
            # Move start position, accounting for overlap
            # Ensure we make progress even with large overlap
            step = max(self.config.chunk_size - self.config.overlap, 1)
            start += step
        
        return chunks
    
    def _chunk_by_sentence(self, text: str) -> List[str]:
        """
        Split text by sentences, grouping to approximate chunk_size
        
        Args:
            text: Text to chunk
            
        Returns:
            List of text chunks
        """
        # Split into sentences using regex
        # Matches periods, exclamation marks, question marks followed by space or end
        sentence_pattern = r'(?<=[.!?])\s+(?=[A-Z])|(?<=[.!?])$'
        sentences = re.split(sentence_pattern, text)
        
        # Clean up sentences
        sentences = [s.strip() for s in sentences if s.strip()]
        
        if not sentences:
            return []
        
        chunks = []
        current_chunk = []
        current_size = 0
        
        for sentence in sentences:
            sentence_size = len(sentence)
            
            # If adding this sentence would exceed chunk_size and we have content
            if current_size + sentence_size > self.config.chunk_size and current_chunk:
                # Save current chunk
                chunk_text = ' '.join(current_chunk)
                chunks.append(chunk_text)
                
                # Start new chunk with overlap
                # Include last few sentences for overlap
                overlap_text = chunk_text[-self.config.overlap:] if self.config.overlap > 0 else ""
                
                # Find sentences that fit in overlap
                overlap_sentences = []
                overlap_size = 0
                for prev_sentence in reversed(current_chunk):
                    if overlap_size + len(prev_sentence) <= self.config.overlap:
                        overlap_sentences.insert(0, prev_sentence)
                        overlap_size += len(prev_sentence)
                    else:
                        break
                
                current_chunk = overlap_sentences + [sentence]
                current_size = sum(len(s) for s in current_chunk)
            else:
                # Add sentence to current chunk
                current_chunk.append(sentence)
                current_size += sentence_size
        
        # Add remaining chunk
        if current_chunk:
            chunks.append(' '.join(current_chunk))
        
        return chunks
    
    def _chunk_by_paragraph(self, text: str) -> List[str]:
        """
        Split text by paragraphs, grouping to approximate chunk_size
        
        Args:
            text: Text to chunk
            
        Returns:
            List of text chunks
        """
        # Split by double newlines (paragraph breaks)
        paragraphs = re.split(r'\n\s*\n', text)
        
        # Clean up paragraphs
        paragraphs = [p.strip() for p in paragraphs if p.strip()]
        
        if not paragraphs:
            return []
        
        chunks = []
        current_chunk = []
        current_size = 0
        
        for paragraph in paragraphs:
            paragraph_size = len(paragraph)
            
            # If a single paragraph is larger than chunk_size, split it by sentences
            if paragraph_size > self.config.chunk_size * 1.5:
                # Save current chunk if any
                if current_chunk:
                    chunks.append('\n\n'.join(current_chunk))
                    current_chunk = []
                    current_size = 0
                
                # Split large paragraph by sentences
                sentence_chunker = TextChunker(
                    ChunkConfig(
                        strategy="sentence",
                        chunk_size=self.config.chunk_size,
                        overlap=self.config.overlap,
                        min_chunk_size=self.config.min_chunk_size
                    )
                )
                para_chunks = sentence_chunker.chunk_text(paragraph)
                chunks.extend(para_chunks)
                continue
            
            # If adding this paragraph would exceed chunk_size and we have content
            if current_size + paragraph_size > self.config.chunk_size and current_chunk:
                # Save current chunk
                chunk_text = '\n\n'.join(current_chunk)
                chunks.append(chunk_text)
                
                # Start new chunk with overlap
                # Include last paragraph(s) for overlap
                overlap_paragraphs = []
                overlap_size = 0
                for prev_para in reversed(current_chunk):
                    if overlap_size + len(prev_para) <= self.config.overlap:
                        overlap_paragraphs.insert(0, prev_para)
                        overlap_size += len(prev_para)
                    else:
                        break
                
                current_chunk = overlap_paragraphs + [paragraph]
                current_size = sum(len(p) for p in current_chunk)
            else:
                # Add paragraph to current chunk
                current_chunk.append(paragraph)
                current_size += paragraph_size
        
        # Add remaining chunk
        if current_chunk:
            chunks.append('\n\n'.join(current_chunk))
        
        return chunks
    
    def chunk_document(self, text: str, metadata: dict = None) -> List[dict]:
        """
        Chunk document and return chunks with metadata
        
        Args:
            text: Document text to chunk
            metadata: Optional metadata to include with each chunk
            
        Returns:
            List of dictionaries with 'text' and 'metadata' keys
        """
        chunks = self.chunk_text(text)
        
        result = []
        for i, chunk in enumerate(chunks):
            chunk_data = {
                'text': chunk,
                'metadata': {
                    'chunk_index': i,
                    'chunk_count': len(chunks),
                    'chunk_size': len(chunk),
                    'strategy': self.config.strategy,
                    **(metadata or {})
                }
            }
            result.append(chunk_data)
        
        return result

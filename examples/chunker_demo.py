"""
Demo script for Text Chunker
Demonstrates different chunking strategies
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.rag_service.chunker import TextChunker, ChunkConfig


def main():
    """Demonstrate chunker functionality"""
    
    # Sample text
    sample_text = """
    Artificial Intelligence has revolutionized many industries. Machine learning algorithms 
    can now process vast amounts of data. Deep learning models achieve remarkable accuracy.
    
    Natural Language Processing enables computers to understand human language. This technology 
    powers chatbots, translation services, and sentiment analysis tools. The applications are 
    endless and continue to grow.
    
    Computer Vision allows machines to interpret visual information. Self-driving cars use 
    computer vision to navigate roads. Medical imaging benefits from AI-powered diagnosis systems.
    These advances improve safety and healthcare outcomes.
    """
    
    print("=" * 70)
    print("TEXT CHUNKER DEMONSTRATION")
    print("=" * 70)
    
    # Demo 1: Fixed Size Chunking
    print("\n1. FIXED SIZE CHUNKING (chunk_size=150, overlap=30)")
    print("-" * 70)
    config1 = ChunkConfig(strategy="fixed_size", chunk_size=150, overlap=30)
    chunker1 = TextChunker(config1)
    chunks1 = chunker1.chunk_text(sample_text)
    
    for i, chunk in enumerate(chunks1, 1):
        print(f"\nChunk {i} ({len(chunk)} chars):")
        print(f"  {chunk[:100]}..." if len(chunk) > 100 else f"  {chunk}")
    
    # Demo 2: Sentence Chunking
    print("\n\n2. SENTENCE CHUNKING (chunk_size=200, overlap=40)")
    print("-" * 70)
    config2 = ChunkConfig(strategy="sentence", chunk_size=200, overlap=40)
    chunker2 = TextChunker(config2)
    chunks2 = chunker2.chunk_text(sample_text)
    
    for i, chunk in enumerate(chunks2, 1):
        print(f"\nChunk {i} ({len(chunk)} chars):")
        print(f"  {chunk[:100]}..." if len(chunk) > 100 else f"  {chunk}")
    
    # Demo 3: Paragraph Chunking
    print("\n\n3. PARAGRAPH CHUNKING (chunk_size=300, overlap=50)")
    print("-" * 70)
    config3 = ChunkConfig(strategy="paragraph", chunk_size=300, overlap=50)
    chunker3 = TextChunker(config3)
    chunks3 = chunker3.chunk_text(sample_text)
    
    for i, chunk in enumerate(chunks3, 1):
        print(f"\nChunk {i} ({len(chunk)} chars):")
        print(f"  {chunk[:100]}..." if len(chunk) > 100 else f"  {chunk}")
    
    # Demo 4: Chunk with metadata
    print("\n\n4. CHUNKING WITH METADATA")
    print("-" * 70)
    config4 = ChunkConfig(strategy="fixed_size", chunk_size=200, overlap=30)
    chunker4 = TextChunker(config4)
    chunks_with_meta = chunker4.chunk_document(
        sample_text,
        metadata={"source": "ai_overview.txt", "topic": "AI"}
    )
    
    print(f"\nTotal chunks: {len(chunks_with_meta)}")
    print(f"\nFirst chunk metadata:")
    for key, value in chunks_with_meta[0]['metadata'].items():
        print(f"  {key}: {value}")
    
    print("\n" + "=" * 70)
    print("DEMO COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()

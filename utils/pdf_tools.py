"""
PDF Tools - Custom tools for PDF text extraction and processing
"""

import re
from typing import Any, Dict, List, Optional
import PyPDF2
from io import BytesIO


class PDFTool:
    """
    Custom tool for extracting and processing PDF content.
    Handles various PDF formats and provides clean, structured output.
    """
    
    def __init__(self):
        self.supported_formats = ['.pdf']
        self.max_pages = 100
        self.chunk_size = 4000
    
    def extract_text(self, pdf_file) -> Dict[str, Any]:
        """
        Extract text from a PDF file.
        
        Args:
            pdf_file: File-like object or path to PDF
            
        Returns:
            Dict with extracted text and metadata
        """
        try:
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            
            pages_content = []
            full_text = []
            
            total_pages = min(len(pdf_reader.pages), self.max_pages)
            
            for page_num in range(total_pages):
                page = pdf_reader.pages[page_num]
                page_text = page.extract_text() or ""
                
                pages_content.append({
                    "page_number": page_num + 1,
                    "text": page_text,
                    "word_count": len(page_text.split())
                })
                
                full_text.append(page_text)
            
            combined_text = "\n\n".join(full_text)
            
            metadata = {
                "total_pages": total_pages,
                "total_words": len(combined_text.split()),
                "total_characters": len(combined_text)
            }
            
            try:
                doc_info = pdf_reader.metadata
                if doc_info:
                    metadata["title"] = doc_info.get("/Title", "")
                    metadata["author"] = doc_info.get("/Author", "")
                    metadata["subject"] = doc_info.get("/Subject", "")
            except:
                pass
            
            return {
                "success": True,
                "text": combined_text,
                "pages": pages_content,
                "metadata": metadata
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "text": "",
                "pages": [],
                "metadata": {}
            }
    
    def clean_text(self, text: str) -> str:
        """
        Clean and normalize extracted PDF text.
        
        Args:
            text: Raw extracted text
            
        Returns:
            Cleaned text
        """
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', text)
        
        text = re.sub(r'[ \t]+', ' ', text)
        
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        text = re.sub(r'-\s*\n\s*', '', text)
        
        lines = text.split('\n')
        cleaned_lines = []
        for line in lines:
            line = line.strip()
            if line:
                cleaned_lines.append(line)
            elif cleaned_lines and cleaned_lines[-1] != '':
                cleaned_lines.append('')
        
        return '\n'.join(cleaned_lines).strip()
    
    def extract_sections(self, text: str) -> List[Dict[str, str]]:
        """
        Extract logical sections from text.
        
        Args:
            text: Cleaned text content
            
        Returns:
            List of sections with headers and content
        """
        sections = []
        
        section_patterns = [
            (r'^(Chapter\s+\d+[.:]?\s*.+?)$', 'chapter'),
            (r'^(Section\s+\d+(?:\.\d+)*[.:]?\s*.+?)$', 'section'),
            (r'^(Unit\s+\d+[.:]?\s*.+?)$', 'unit'),
            (r'^(\d+\.\s+[A-Z].+?)$', 'numbered'),
            (r'^([A-Z][A-Z\s]{5,})$', 'caps_header'),
        ]
        
        lines = text.split('\n')
        current_section = None
        current_content = []
        current_type = "auto"
        
        for line in lines:
            is_header = False
            header_type = None
            
            for pattern, h_type in section_patterns:
                if re.match(pattern, line.strip(), re.IGNORECASE):
                    is_header = True
                    header_type = h_type
                    break
            
            if is_header:
                if current_section:
                    sections.append({
                        "header": current_section,
                        "content": '\n'.join(current_content).strip(),
                        "type": current_type
                    })
                current_section = line.strip()
                current_type = header_type or "auto"
                current_content = []
            else:
                current_content.append(line)
        
        if current_section:
            sections.append({
                "header": current_section,
                "content": '\n'.join(current_content).strip(),
                "type": current_type
            })
        
        if not sections and text:
            chunks = self.chunk_text(text)
            for i, chunk in enumerate(chunks):
                sections.append({
                    "header": f"Section {i + 1}",
                    "content": chunk,
                    "type": "auto"
                })
        
        return sections
    
    def chunk_text(self, text: str, chunk_size: Optional[int] = None, 
                   overlap: int = 200) -> List[str]:
        """
        Split text into overlapping chunks for processing.
        
        Args:
            text: Text to chunk
            chunk_size: Maximum characters per chunk
            overlap: Characters of overlap between chunks
            
        Returns:
            List of text chunks
        """
        chunk_size = chunk_size or self.chunk_size
        
        if len(text) <= chunk_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + chunk_size
            
            if end < len(text):
                last_period = text.rfind('.', start, end)
                last_newline = text.rfind('\n', start, end)
                break_point = max(last_period, last_newline)
                
                if break_point > start + chunk_size // 2:
                    end = break_point + 1
            
            chunks.append(text[start:end].strip())
            start = end - overlap
        
        return chunks
    
    def extract_formulas(self, text: str) -> List[Dict[str, str]]:
        """
        Extract mathematical formulas and equations from text.
        
        Args:
            text: Text content
            
        Returns:
            List of formulas with context
        """
        formulas = []
        
        patterns = [
            (r'([A-Za-z]+)\s*=\s*([^.;]+[.;])', 'equation'),
            (r'(\$[^$]+\$)', 'latex_inline'),
            (r'(\$\$[^$]+\$\$)', 'latex_block'),
            (r'([A-Z]\s*[=<>≤≥≠]\s*[^.;]+)', 'inequality'),
            (r'(∫[^∫]+d[a-z])', 'integral'),
            (r'(∑[^∑]+)', 'summation'),
            (r'(lim[^=]+=[^.;]+)', 'limit'),
        ]
        
        for pattern, formula_type in patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                formula_text = match if isinstance(match, str) else match[0]
                if len(formula_text) < 200:
                    formulas.append({
                        "formula": formula_text.strip(),
                        "type": formula_type
                    })
        
        seen = set()
        unique_formulas = []
        for f in formulas:
            if f["formula"] not in seen:
                seen.add(f["formula"])
                unique_formulas.append(f)
        
        return unique_formulas[:30]
    
    def get_document_stats(self, text: str) -> Dict[str, Any]:
        """
        Get statistics about the document.
        
        Args:
            text: Document text
            
        Returns:
            Dict with document statistics
        """
        words = text.split()
        sentences = re.split(r'[.!?]+', text)
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
        
        word_freq = {}
        for word in words:
            word_clean = re.sub(r'[^\w]', '', word.lower())
            if len(word_clean) > 3:
                word_freq[word_clean] = word_freq.get(word_clean, 0) + 1
        
        top_words = sorted(word_freq.items(), key=lambda x: -x[1])[:20]
        
        avg_word_length = sum(len(w) for w in words) / len(words) if words else 0
        avg_sentence_length = len(words) / len(sentences) if sentences else 0
        
        return {
            "word_count": len(words),
            "sentence_count": len(sentences),
            "paragraph_count": len(paragraphs),
            "character_count": len(text),
            "avg_word_length": round(avg_word_length, 2),
            "avg_sentence_length": round(avg_sentence_length, 2),
            "top_keywords": top_words,
            "reading_time_minutes": round(len(words) / 200, 1)
        }

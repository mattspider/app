import pdfplumber
from typing import List, Dict, Any
import logging

logger = logging.getLogger(__name__)


def extract_text_from_pdf(pdf_path: str) -> str:
    """Extrai todo o texto de um PDF"""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            text = ""
            for page in pdf.pages:
                text += page.extract_text() or ""
            return text
    except Exception as e:
        logger.error(f"Erro ao extrair texto do PDF: {e}")
        raise


def extract_tables_from_pdf(pdf_path: str) -> List[List[List[str]]]:
    """Extrai todas as tabelas de um PDF"""
    tables = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                page_tables = page.extract_tables()
                if page_tables:
                    tables.extend(page_tables)
        return tables
    except Exception as e:
        logger.error(f"Erro ao extrair tabelas do PDF: {e}")
        return []


def extract_text_and_tables(pdf_path: str) -> Dict[str, Any]:
    """Extrai texto e tabelas de um PDF"""
    return {
        "text": extract_text_from_pdf(pdf_path),
        "tables": extract_tables_from_pdf(pdf_path)
    }


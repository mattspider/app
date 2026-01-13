import re
from typing import Optional
from parsers.base import BaseParser
from parsers.extractors.generic import GenericExtractor
import logging

logger = logging.getLogger(__name__)

# Padrões para detectar bancos comuns
BANK_PATTERNS = {
    "banco_do_brasil": [
        r"banco\s+do\s+brasil",
        r"bb\s+sa",
        r"banco\s+brasil"
    ],
    "bradesco": [
        r"bradesco",
        r"banco\s+bradesco"
    ],
    "itau": [
        r"itau",
        r"ita[uú]",
        r"banco\s+itau"
    ],
    "santander": [
        r"santander",
        r"banco\s+santander"
    ],
    "caixa": [
        r"caixa\s+econ[oô]mica",
        r"cef",
        r"caixa\s+federal"
    ],
    "nubank": [
        r"nubank",
        r"nu\s+bank"
    ],
    "inter": [
        r"banco\s+inter",
        r"inter\s+medium"
    ]
}


class BankDetector:
    """Detecta qual banco é baseado no conteúdo do PDF"""
    
    @staticmethod
    def detect_bank(text: str) -> Optional[str]:
        """
        Detecta o banco baseado em padrões no texto
        Retorna o nome do banco ou None se não detectar
        """
        text_lower = text.lower()
        
        for bank_name, patterns in BANK_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, text_lower, re.IGNORECASE):
                    logger.info(f"Banco detectado: {bank_name}")
                    return bank_name
        
        logger.info("Banco não detectado, usando parser genérico")
        return None
    
    @staticmethod
    def get_parser(pdf_path: str, text: str) -> BaseParser:
        """
        Retorna o parser apropriado baseado na detecção do banco
        Por enquanto, sempre retorna o parser genérico
        (parsers específicos podem ser adicionados depois)
        """
        bank = BankDetector.detect_bank(text)
        
        # Por enquanto, sempre usa o parser genérico
        # Parsers específicos podem ser adicionados aqui
        # if bank == "nubank":
        #     return NubankExtractor(pdf_path)
        # elif bank == "itau":
        #     return ItauExtractor(pdf_path)
        
        return GenericExtractor(pdf_path)


from abc import ABC, abstractmethod
from typing import List, Optional
from models.transaction import Transaction
from models.summary import Summary
import logging

logger = logging.getLogger(__name__)


class BaseParser(ABC):
    """Classe base para parsers de PDFs de faturas bancárias"""
    
    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        self.logger = logging.getLogger(self.__class__.__name__)
    
    @abstractmethod
    def extract_transactions(self) -> List[Transaction]:
        """Extrai transações do PDF"""
        pass
    
    @abstractmethod
    def extract_summary(self) -> Optional[Summary]:
        """Extrai resumo da fatura"""
        pass
    
    @abstractmethod
    def can_parse(self) -> bool:
        """Verifica se este parser pode processar o PDF"""
        pass


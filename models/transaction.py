from pydantic import BaseModel
from datetime import date
from typing import Optional
from decimal import Decimal


class Transaction(BaseModel):
    """Modelo para representar uma transação bancária"""
    data: date
    descricao: str
    valor: Decimal
    tipo: str  # "débito" ou "crédito"
    categoria: Optional[str] = None
    
    class Config:
        json_encoders = {
            Decimal: str,
            date: str
        }


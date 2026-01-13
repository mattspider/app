from pydantic import BaseModel
from datetime import date
from decimal import Decimal
from typing import Optional


class Summary(BaseModel):
    """Modelo para representar o resumo da fatura bancária"""
    periodo_inicio: Optional[date] = None
    periodo_fim: Optional[date] = None
    saldo_inicial: Optional[Decimal] = None
    total_debitos: Optional[Decimal] = None
    total_creditos: Optional[Decimal] = None
    saldo_final: Optional[Decimal] = None
    
    class Config:
        json_encoders = {
            Decimal: str,
            date: str
        }


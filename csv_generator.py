import pandas as pd
import io
from typing import List
from decimal import Decimal
from models.transaction import Transaction
from models.summary import Summary
import logging

logger = logging.getLogger(__name__)


class CSVGenerator:
    """Gera CSVs a partir de transações e resumos"""
    
    @staticmethod
    def _format_currency(value: Decimal) -> str:
        """Formata valor como moeda brasileira (R$ 1.234.567,89)"""
        if value is None:
            return ""
        # Converte para float para formatação
        float_value = float(value)
        
        # Trata sinal negativo
        is_negative = float_value < 0
        abs_value = abs(float_value)
        
        # Separa parte inteira e decimal
        parts = f"{abs_value:.2f}".split('.')
        integer_part = parts[0]
        decimal_part = parts[1] if len(parts) > 1 else "00"
        
        # Adiciona separador de milhar (ponto) na parte inteira
        integer_formatted = ""
        for i, digit in enumerate(reversed(integer_part)):
            if i > 0 and i % 3 == 0:
                integer_formatted = "." + integer_formatted
            integer_formatted = digit + integer_formatted
        
        sign = "-" if is_negative else ""
        return f"{sign}R$ {integer_formatted},{decimal_part}"
    
    @staticmethod
    def _format_number(value: Decimal) -> str:
        """Formata número com separador de milhar (1.234.567,89)"""
        if value is None:
            return ""
        float_value = float(value)
        
        # Separa parte inteira e decimal
        parts = f"{float_value:.2f}".split('.')
        integer_part = parts[0]
        decimal_part = parts[1] if len(parts) > 1 else "00"
        
        # Adiciona separador de milhar (ponto) na parte inteira
        integer_formatted = ""
        for i, digit in enumerate(reversed(integer_part)):
            if i > 0 and i % 3 == 0:
                integer_formatted = "." + integer_formatted
            integer_formatted = digit + integer_formatted
        
        return f"{integer_formatted},{decimal_part}"
    
    @staticmethod
    def _capitalize_type(tipo: str) -> str:
        """Capitaliza o tipo de transação"""
        if not tipo:
            return ""
        return tipo.capitalize()
    
    @staticmethod
    def generate_transactions_csv(transactions: List[Transaction]) -> str:
        """Gera CSV de transações com formatação melhorada"""
        if not transactions:
            return ""
        
        data = []
        for t in transactions:
            data.append({
                "Data": t.data.strftime("%d/%m/%Y"),
                "Descrição": t.descricao.strip() if t.descricao else "",
                "Valor": CSVGenerator._format_currency(t.valor),
                "Tipo": CSVGenerator._capitalize_type(t.tipo),
                "Categoria": t.categoria.strip() if t.categoria else ""
            })
        
        df = pd.DataFrame(data)
        output = io.StringIO()
        # Usa lineterminator='\n' para evitar linhas em branco extras
        df.to_csv(
            output, 
            index=False, 
            encoding='utf-8-sig',
            lineterminator='\n',
            sep=','
        )
        csv_content = output.getvalue()
        # Remove linhas em branco extras que possam ter sido criadas
        lines = [line for line in csv_content.split('\n') if line.strip()]
        return '\n'.join(lines)
    
    @staticmethod
    def generate_summary_csv(summary: Summary) -> str:
        """Gera CSV de resumo com formatação melhorada"""
        if not summary:
            return ""
        
        data = {
            "Campo": [],
            "Valor": []
        }
        
        # Ordem lógica: período, saldos, totais
        if summary.periodo_inicio:
            data["Campo"].append("Período Início")
            data["Valor"].append(summary.periodo_inicio.strftime("%d/%m/%Y"))
        
        if summary.periodo_fim:
            data["Campo"].append("Período Fim")
            data["Valor"].append(summary.periodo_fim.strftime("%d/%m/%Y"))
        
        if summary.saldo_inicial is not None:
            data["Campo"].append("Saldo Inicial")
            data["Valor"].append(CSVGenerator._format_currency(summary.saldo_inicial))
        
        if summary.total_debitos is not None:
            data["Campo"].append("Total Débitos")
            data["Valor"].append(CSVGenerator._format_currency(summary.total_debitos))
        
        if summary.total_creditos is not None:
            data["Campo"].append("Total Créditos")
            data["Valor"].append(CSVGenerator._format_currency(summary.total_creditos))
        
        if summary.saldo_final is not None:
            data["Campo"].append("Saldo Final")
            data["Valor"].append(CSVGenerator._format_currency(summary.saldo_final))
        
        if not data["Campo"]:
            return ""
        
        df = pd.DataFrame(data)
        output = io.StringIO()
        # Usa lineterminator='\n' para evitar linhas em branco extras
        df.to_csv(
            output, 
            index=False, 
            encoding='utf-8-sig',
            lineterminator='\n',
            sep=','
        )
        csv_content = output.getvalue()
        # Remove linhas em branco extras que possam ter sido criadas
        lines = [line for line in csv_content.split('\n') if line.strip()]
        return '\n'.join(lines)


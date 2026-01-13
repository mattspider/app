import re
from typing import List, Optional
from datetime import datetime
from decimal import Decimal, InvalidOperation
from parsers.base import BaseParser
from models.transaction import Transaction
from models.summary import Summary
from utils.pdf_utils import extract_text_and_tables
import logging

logger = logging.getLogger(__name__)


class GenericExtractor(BaseParser):
    """Extrator genérico que funciona com diferentes formatos de PDFs bancários"""
    
    def __init__(self, pdf_path: str):
        super().__init__(pdf_path)
        self.data = None
        self._load_data()
    
    def _load_data(self):
        """Carrega texto e tabelas do PDF"""
        try:
            self.data = extract_text_and_tables(self.pdf_path)
        except Exception as e:
            self.logger.error(f"Erro ao carregar dados do PDF: {e}")
            self.data = {"text": "", "tables": []}
    
    def can_parse(self) -> bool:
        """Sempre retorna True pois é o parser genérico"""
        return True
    
    def extract_transactions(self) -> List[Transaction]:
        """Extrai transações usando padrões genéricos"""
        transactions = []
        text = self.data.get("text", "")
        tables = self.data.get("tables", [])
        
        # Tenta extrair de tabelas primeiro
        for table in tables:
            table_transactions = self._extract_from_table(table)
            transactions.extend(table_transactions)
        
        # Se não encontrou em tabelas, tenta extrair do texto
        if not transactions:
            text_transactions = self._extract_from_text(text)
            transactions.extend(text_transactions)
        
        # Remove duplicatas e ordena por data
        transactions = self._deduplicate_and_sort(transactions)
        
        self.logger.info(f"Extraídas {len(transactions)} transações")
        return transactions
    
    def _extract_from_table(self, table: List[List[str]]) -> List[Transaction]:
        """Extrai transações de uma tabela"""
        transactions = []
        
        if not table or len(table) < 2:
            return transactions
        
        # Tenta identificar cabeçalho
        header = table[0] if table else []
        
        # Procura por colunas comuns
        date_col = self._find_column_index(header, ["data", "date", "dt"])
        desc_col = self._find_column_index(header, ["descrição", "descricao", "desc", "histórico", "historico"])
        value_col = self._find_column_index(header, ["valor", "value", "vlr"])
        type_col = self._find_column_index(header, ["tipo", "type", "d/c", "débito", "credito"])
        
        # Se não encontrou cabeçalho, tenta inferir das primeiras linhas
        if date_col is None:
            date_col = 0
        if desc_col is None:
            desc_col = 1
        if value_col is None:
            # Procura a última coluna numérica
            for i in range(len(header) - 1, -1, -1):
                if self._is_numeric_column(table, i):
                    value_col = i
                    break
        
        # Processa linhas da tabela
        for row in table[1:]:
            if len(row) <= max(date_col or 0, desc_col or 0, value_col or 0):
                continue
            
            try:
                # Extrai data
                date_str = row[date_col] if date_col and date_col < len(row) else None
                transaction_date = self._parse_date(date_str)
                
                if not transaction_date:
                    continue
                
                # Extrai descrição
                desc = row[desc_col] if desc_col and desc_col < len(row) else ""
                desc = desc.strip() if desc else "Transação não identificada"
                
                # Extrai valor
                value_str = row[value_col] if value_col and value_col < len(row) else None
                value = self._parse_value(value_str)
                
                if value is None:
                    continue
                
                # Determina tipo
                transaction_type = self._determine_type(row, type_col, value)
                
                transactions.append(Transaction(
                    data=transaction_date,
                    descricao=desc,
                    valor=value,
                    tipo=transaction_type
                ))
            except Exception as e:
                self.logger.debug(f"Erro ao processar linha da tabela: {e}")
                continue
        
        return transactions
    
    def _extract_from_text(self, text: str) -> List[Transaction]:
        """Extrai transações do texto usando regex"""
        transactions = []
        
        # Padrões comuns para transações
        # Formato: DD/MM/YYYY ou DD/MM/YY seguido de descrição e valor
        patterns = [
            # DD/MM/YYYY descrição R$ valor
            r'(\d{1,2}/\d{1,2}/\d{2,4})\s+([^\d]+?)\s+([R$]?\s*[\d.,]+)',
            # DD/MM descrição valor
            r'(\d{1,2}/\d{1,2})\s+([^\d]+?)\s+([R$]?\s*[\d.,]+)',
        ]
        
        for pattern in patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                try:
                    date_str = match.group(1)
                    desc = match.group(2).strip()
                    value_str = match.group(3)
                    
                    transaction_date = self._parse_date(date_str)
                    value = self._parse_value(value_str)
                    
                    if transaction_date and value:
                        transaction_type = "débito" if value < 0 else "crédito"
                        transactions.append(Transaction(
                            data=transaction_date,
                            descricao=desc,
                            valor=abs(value),
                            tipo=transaction_type
                        ))
                except Exception as e:
                    self.logger.debug(f"Erro ao processar match: {e}")
                    continue
        
        return transactions
    
    def _find_column_index(self, header: List[str], keywords: List[str]) -> Optional[int]:
        """Encontra o índice de uma coluna baseado em palavras-chave"""
        for i, col in enumerate(header):
            if col:
                col_lower = col.lower()
                for keyword in keywords:
                    if keyword.lower() in col_lower:
                        return i
        return None
    
    def _is_numeric_column(self, table: List[List[str]], col_index: int) -> bool:
        """Verifica se uma coluna contém principalmente valores numéricos"""
        numeric_count = 0
        total_count = 0
        
        for row in table[1:6]:  # Verifica primeiras 5 linhas
            if col_index < len(row) and row[col_index]:
                total_count += 1
                if self._parse_value(row[col_index]) is not None:
                    numeric_count += 1
        
        return total_count > 0 and numeric_count / total_count > 0.5
    
    def _parse_date(self, date_str: Optional[str]) -> Optional[datetime]:
        """Tenta fazer parse de uma data em vários formatos"""
        if not date_str:
            return None
        
        date_str = date_str.strip()
        
        # Formatos comuns
        formats = [
            "%d/%m/%Y",
            "%d/%m/%y",
            "%d-%m-%Y",
            "%d-%m-%y",
            "%Y-%m-%d",
        ]
        
        for fmt in formats:
            try:
                return datetime.strptime(date_str, fmt).date()
            except:
                continue
        
        return None
    
    def _parse_value(self, value_str: Optional[str]) -> Optional[Decimal]:
        """Tenta fazer parse de um valor monetário"""
        if not value_str:
            return None
        
        # Remove caracteres não numéricos exceto vírgula e ponto
        cleaned = re.sub(r'[^\d,.-]', '', str(value_str))
        cleaned = cleaned.replace('.', '').replace(',', '.')
        
        try:
            value = Decimal(cleaned)
            return value
        except (InvalidOperation, ValueError):
            return None
    
    def _determine_type(self, row: List[str], type_col: Optional[int], value: Decimal) -> str:
        """Determina se é débito ou crédito"""
        if type_col is not None and type_col < len(row):
            type_str = row[type_col].lower()
            if any(x in type_str for x in ["débito", "debito", "d", "db"]):
                return "débito"
            elif any(x in type_str for x in ["crédito", "credito", "c", "cr"]):
                return "crédito"
        
        # Se não encontrou, assume baseado no sinal do valor
        # (valores negativos geralmente são débitos)
        return "débito" if value < 0 else "crédito"
    
    def _deduplicate_and_sort(self, transactions: List[Transaction]) -> List[Transaction]:
        """Remove duplicatas e ordena por data"""
        seen = set()
        unique = []
        
        for t in transactions:
            key = (t.data, t.descricao, t.valor)
            if key not in seen:
                seen.add(key)
                unique.append(t)
        
        return sorted(unique, key=lambda x: x.data)
    
    def extract_summary(self) -> Optional[Summary]:
        """Extrai resumo da fatura"""
        text = self.data.get("text", "")
        tables = self.data.get("tables", [])
        
        summary = Summary()
        
        # Procura por padrões de resumo no texto
        # Saldo inicial
        saldo_inicial_match = re.search(
            r'saldo\s+inicial[:\s]+([R$]?\s*[\d.,]+)',
            text,
            re.IGNORECASE
        )
        if saldo_inicial_match:
            summary.saldo_inicial = self._parse_value(saldo_inicial_match.group(1))
        
        # Saldo final
        saldo_final_match = re.search(
            r'saldo\s+final[:\s]+([R$]?\s*[\d.,]+)',
            text,
            re.IGNORECASE
        )
        if saldo_final_match:
            summary.saldo_final = self._parse_value(saldo_final_match.group(1))
        
        # Total débitos
        debitos_match = re.search(
            r'total\s+d[eé]bitos?[:\s]+([R$]?\s*[\d.,]+)',
            text,
            re.IGNORECASE
        )
        if debitos_match:
            summary.total_debitos = self._parse_value(debitos_match.group(1))
        
        # Total créditos
        creditos_match = re.search(
            r'total\s+cr[eé]ditos?[:\s]+([R$]?\s*[\d.,]+)',
            text,
            re.IGNORECASE
        )
        if creditos_match:
            summary.total_creditos = self._parse_value(creditos_match.group(1))
        
        # Período
        periodo_match = re.search(
            r'per[ií]odo[:\s]+(\d{1,2}/\d{1,2}/\d{2,4})\s+[aà]\s+(\d{1,2}/\d{1,2}/\d{2,4})',
            text,
            re.IGNORECASE
        )
        if periodo_match:
            summary.periodo_inicio = self._parse_date(periodo_match.group(1))
            summary.periodo_fim = self._parse_date(periodo_match.group(2))
        
        # Se não encontrou nada, tenta calcular a partir das transações
        if not summary.saldo_inicial and not summary.saldo_final:
            transactions = self.extract_transactions()
            if transactions:
                debitos = sum(t.valor for t in transactions if t.tipo == "débito")
                creditos = sum(t.valor for t in transactions if t.tipo == "crédito")
                summary.total_debitos = debitos
                summary.total_creditos = creditos
                summary.periodo_inicio = min(t.data for t in transactions)
                summary.periodo_fim = max(t.data for t in transactions)
        
        return summary if any([summary.saldo_inicial, summary.saldo_final, 
                               summary.total_debitos, summary.total_creditos]) else None


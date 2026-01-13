import sys
from pathlib import Path

# Adiciona o diretório pai ao PYTHONPATH para encontrar o módulo 'app'
current_dir = Path(__file__).parent.absolute()
parent_dir = current_dir.parent
if str(parent_dir) not in sys.path:
    sys.path.insert(0, str(parent_dir))

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse, FileResponse
import tempfile
import os
import base64
import logging
import time
import gc
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

from parsers.bank_detector import BankDetector
from utils.pdf_utils import extract_text_from_pdf
from csv_generator import CSVGenerator

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Cria pasta de output se não existir
OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

app = FastAPI(
    title="PDF to CSV Converter",
    description="Microserviço para converter PDFs de faturas bancárias em CSV",
    version="1.0.0"
)


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "pdf-to-csv-converter"}


@app.post("/convert")
async def convert_pdf_to_csv(file: UploadFile = File(...)) -> Dict[str, Any]:
    """
    Converte um PDF de fatura bancária em CSVs (transações e resumo)
    
    Args:
        file: Arquivo PDF a ser processado
    
    Returns:
        JSON com CSVs em base64 e metadados
    """
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Arquivo deve ser um PDF")
    
    # Salva arquivo temporário
    tmp_file_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp_file:
            content = await file.read()
            tmp_file.write(content)
            tmp_file_path = tmp_file.name
        
        # Garante que o arquivo foi fechado antes de processar
        logger.info(f"Processando arquivo: {file.filename}")
        
        # Extrai texto para detecção de banco
        text = extract_text_from_pdf(tmp_file_path)
        
        # Detecta banco e obtém parser apropriado
        parser = BankDetector.get_parser(tmp_file_path, text)
        
        # Extrai dados
        transactions = parser.extract_transactions()
        summary = parser.extract_summary()
        
        if not transactions and not summary:
            raise HTTPException(
                status_code=422,
                detail="Não foi possível extrair dados do PDF. O formato pode não ser suportado."
            )
        
        # Gera CSVs
        transactions_csv = CSVGenerator.generate_transactions_csv(transactions)
        summary_csv = CSVGenerator.generate_summary_csv(summary)
        
        # Detecta banco
        bank_detected = BankDetector.detect_bank(text)
        
        # Gera nomes únicos para os arquivos CSV
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = Path(file.filename).stem  # Nome sem extensão
        safe_base_name = "".join(c for c in base_name if c.isalnum() or c in (' ', '-', '_')).strip()
        safe_base_name = safe_base_name.replace(' ', '_')[:50]  # Limita tamanho
        
        transactions_filename = f"{safe_base_name}_transacoes_{timestamp}.csv"
        summary_filename = f"{safe_base_name}_resumo_{timestamp}.csv"
        
        transactions_filepath = OUTPUT_DIR / transactions_filename
        summary_filepath = OUTPUT_DIR / summary_filename
        
        # Salva arquivos CSV
        saved_files = {}
        if transactions_csv:
            with open(transactions_filepath, 'w', encoding='utf-8-sig') as f:
                f.write(transactions_csv)
            saved_files["transactions"] = transactions_filename
            logger.info(f"CSV de transações salvo: {transactions_filepath}")
        
        if summary_csv:
            with open(summary_filepath, 'w', encoding='utf-8-sig') as f:
                f.write(summary_csv)
            saved_files["summary"] = summary_filename
            logger.info(f"CSV de resumo salvo: {summary_filepath}")
        
        # Converte para base64 (mantém compatibilidade)
        transactions_b64 = base64.b64encode(
            transactions_csv.encode('utf-8-sig')
        ).decode('utf-8') if transactions_csv else None
        
        summary_b64 = base64.b64encode(
            summary_csv.encode('utf-8-sig')
        ).decode('utf-8') if summary_csv else None
        
        # Prepara resposta
        response = {
            "filename": file.filename,
            "bank_detected": bank_detected,
            "transactions_count": len(transactions),
            "transactions_csv": transactions_b64,
            "summary_csv": summary_b64,
            "has_summary": summary is not None,
            "saved_files": saved_files,
            "download_urls": {
                "transactions": f"/download/{transactions_filename}" if transactions_csv else None,
                "summary": f"/download/{summary_filename}" if summary_csv else None
            }
        }
        
        logger.info(f"Conversão concluída: {len(transactions)} transações extraídas")
        
        # Libera referências ao parser antes de tentar deletar o arquivo
        del parser
        del text
        gc.collect()  # Força garbage collection para liberar recursos
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro ao processar PDF: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao processar PDF: {str(e)}"
        )
    finally:
        # Remove arquivo temporário com tratamento robusto para Windows
        if tmp_file_path and os.path.exists(tmp_file_path):
            # Aguarda um pouco para garantir que todos os recursos foram liberados
            time.sleep(0.2)
            max_attempts = 5
            for attempt in range(max_attempts):
                try:
                    os.unlink(tmp_file_path)
                    break  # Sucesso, sai do loop
                except PermissionError:
                    if attempt < max_attempts - 1:
                        # Aguarda mais um pouco antes de tentar novamente
                        time.sleep(0.2 * (attempt + 1))
                    else:
                        # Última tentativa falhou, apenas loga o aviso
                        logger.warning(f"Não foi possível deletar arquivo temporário após {max_attempts} tentativas: {tmp_file_path}")
                except FileNotFoundError:
                    # Arquivo já foi deletado, tudo bem
                    break


@app.get("/download/{filename}")
async def download_csv(filename: str):
    """
    Endpoint para baixar arquivos CSV gerados
    
    Args:
        filename: Nome do arquivo CSV a ser baixado
    
    Returns:
        Arquivo CSV para download
    """
    file_path = OUTPUT_DIR / filename
    
    # Validação de segurança: garante que o arquivo está na pasta output
    if not file_path.exists() or not str(file_path).startswith(str(OUTPUT_DIR)):
        raise HTTPException(status_code=404, detail="Arquivo não encontrado")
    
    # Verifica se é um arquivo CSV
    if not filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Apenas arquivos CSV podem ser baixados")
    
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type='text/csv'
    )


@app.get("/list-files")
async def list_csv_files():
    """
    Lista todos os arquivos CSV disponíveis na pasta output
    """
    csv_files = []
    for file_path in OUTPUT_DIR.glob("*.csv"):
        stat = file_path.stat()
        csv_files.append({
            "filename": file_path.name,
            "size": stat.st_size,
            "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
            "download_url": f"/download/{file_path.name}"
        })
    
    # Ordena por data de criação (mais recentes primeiro)
    csv_files.sort(key=lambda x: x["created"], reverse=True)
    
    return {
        "count": len(csv_files),
        "files": csv_files
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)


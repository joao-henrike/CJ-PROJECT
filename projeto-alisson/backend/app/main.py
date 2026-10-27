from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from .database import conectar

app = FastAPI(title="Banco Integrador - API", version="0.1.0")


@app.get("/health")
def health():
    try:
        with conectar() as conn:
            cur = conn.cursor()
            try:
                cur.execute("SELECT 1")
                cur.fetchone()
            finally:
                cur.close()
    except Exception:
        raise HTTPException(status_code=503, detail="Banco de dados indisponivel")
    return {"status": "ok", "database": "connected"}


class IdentificacaoCPF(BaseModel):
    cpf: str = Field(pattern=r"^[0-9]{11}$")


@app.post("/api/primeiro-acesso/identificacao")
def identificar_cliente(dados: IdentificacaoCPF):
    try:
        with conectar() as conn:
            cur = conn.cursor()
            try:
                cur.execute(
                    "SELECT id_cliente FROM clientes WHERE cpf = ? AND status = 'ATIVO' LIMIT 1",
                    (dados.cpf,),
                )
                encontrado = cur.fetchone() is not None
            finally:
                cur.close()
    except Exception:
        raise HTTPException(status_code=503, detail="Banco de dados indisponivel")
    if not encontrado:
        raise HTTPException(status_code=404, detail="Cliente nao encontrado")
    return {"status": "OK"}

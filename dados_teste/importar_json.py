#!/usr/bin/env python3
"""Importa dados ficticios em MariaDB 11.4, somente para banco de testes."""
import argparse
import json
import os
from pathlib import Path
from decimal import Decimal
import mariadb

ROOT = Path(__file__).resolve().parent

def carregar(nome):
    with (ROOT / nome).open(encoding="utf-8") as arquivo:
        return json.load(arquivo)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--confirmar-teste", action="store_true", help="Obrigatorio para inserir")
    args = p.parse_args()
    if not args.confirmar_teste:
        p.error("Use --confirmar-teste somente no banco de testes, apos revisar o README.")
    if os.environ.get("DB_PORT", "3307") != "3307":
        p.error("Porta diferente de 3307: importacao bloqueada por seguranca.")
    if os.environ.get("DB_NAME", "banco_integrador") != "banco_integrador":
        p.error("Banco inesperado: importacao bloqueada.")
    senha = os.environ.get("DB_PASSWORD")
    if not senha:
        p.error("Defina DB_PASSWORD no ambiente, sem colocar senha no repositorio.")
    clientes = carregar("clientes.json")
    contas = carregar("contas.json")
    conn = mariadb.connect(host="127.0.0.1", port=3307,
        user=os.environ.get("DB_USER", "root"), password=senha,
        database="banco_integrador", autocommit=False)
    try:
        cur = conn.cursor()
        for c in clientes:
            cur.execute("SELECT id_cliente, nome_completo FROM clientes WHERE cpf=?", (c["cpf"],))
            encontrado = cur.fetchone()
            if encontrado:
                if encontrado[1] != c["nome_completo"]:
                    raise ValueError("CPF existente com nome divergente: " + c["cpf"])
                continue
            cur.execute("""INSERT INTO clientes
              (nome_completo, cpf, data_nascimento, email, telefone, status)
              VALUES (?, ?, ?, ?, ?, ?)""",
              (c["nome_completo"],c["cpf"],c["data_nascimento"],c["email"],c["telefone"],c["status"]))
        for a in contas:
            cur.execute("SELECT id_cliente FROM clientes WHERE cpf=?", (a["cpf_cliente"],))
            cliente = cur.fetchone()
            if not cliente:
                raise ValueError("Cliente nao encontrado: " + a["cpf_cliente"])
            id_cliente = cliente[0]
            cur.execute("SELECT id_conta, id_cliente FROM contas WHERE agencia=? AND numero_conta=?",
                (a["agencia"],a["numero_conta"]))
            conta = cur.fetchone()
            if conta:
                if conta[1] != id_cliente:
                    raise ValueError("Conta associada a outro cliente: " + a["numero_conta"])
                id_conta = conta[0]
            else:
                cur.execute("""INSERT INTO contas (id_cliente, agencia, numero_conta, tipo_conta, status)
                    VALUES (?, ?, ?, ?, ?)""",
                    (id_cliente,a["agencia"],a["numero_conta"],a["tipo_conta"],a["status"]))
                id_conta = cur.lastrowid
            cur.execute("SELECT saldo_disponivel FROM saldos WHERE id_conta=?", (id_conta,))
            if cur.fetchone() is None:
                cur.execute("INSERT INTO saldos (id_conta,saldo_disponivel) VALUES (?,?)",
                    (id_conta,Decimal(a["saldo_inicial"])))
        conn.commit()
        print("Importacao concluida. Registros preexistentes e saldos nao foram sobrescritos.")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    main()

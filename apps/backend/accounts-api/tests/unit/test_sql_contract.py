"""Contrato SQL <-> modelos, verificado sobre o TEXTO de `repositories.py`.

Se uma coluna for renomeada no SELECT (ou um campo no dataclass), o `Modelo(**linha)`
quebraria em runtime. Este teste pega a divergência sem precisar de banco nem do
driver instalado.
"""

import dataclasses
import re
import unittest
from pathlib import Path

from accounts_api import models

SOURCE = (Path(__file__).parents[2] / "accounts_api" / "repositories.py").read_text("utf-8")


def select_columns(sql: str) -> list[str]:
    """Nomes das colunas devolvidas pelo primeiro SELECT (alias após AS, ou o nome após o ponto)."""
    body = re.search(r"SELECT\s+(.*?)\s+FROM\b", sql, re.S | re.I).group(1)
    parts, depth, current = [], 0, ""
    for char in body:
        depth += char == "("
        depth -= char == ")"
        if char == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += char
    parts.append(current)
    names = []
    for part in parts:
        part = " ".join(part.split())
        alias = re.search(r"\bAS\s+(\w+)$", part, re.I)
        names.append(alias.group(1) if alias else part.split(".")[-1].split()[-1])
    return names


def sql_constant(name: str) -> str:
    return re.search(rf'^{name}\s*=\s*"""(.*?)"""', SOURCE, re.S | re.M).group(1)


def fields_of(cls: type) -> set[str]:
    return {f.name for f in dataclasses.fields(cls)}


class SqlContractTests(unittest.TestCase):
    def test_extrato_casa_com_statementrow(self) -> None:
        self.assertEqual(set(select_columns(sql_constant("_STATEMENT_SQL"))), fields_of(models.StatementRow))

    def test_comprovante_casa_com_receiptrow(self) -> None:
        self.assertEqual(set(select_columns(sql_constant("_RECEIPT_SQL"))), fields_of(models.ReceiptRow))

    def test_perfil_tem_as_colunas_lidas_pelo_repositorio(self) -> None:
        columns = set(select_columns(sql_constant("_PROFILE_SQL")))
        for needed in (
            "customer_id",
            "full_name",
            "document_id",
            "customer_since",
            "account_id",
            "account_number",
            "balance_cents",
            "status",
        ):
            self.assertIn(needed, columns)

    def test_lookup_devolve_as_colunas_lidas(self) -> None:
        self.assertTrue(
            {"account_number", "status", "full_name"} <= set(select_columns(sql_constant("_LOOKUP_SQL").strip("() \n")))
        )

    def test_conta_e_trava_casam_com_seus_modelos(self) -> None:
        self.assertEqual(
            set(select_columns(sql_constant("_ACCOUNT_BY_CUSTOMER_SQL"))), fields_of(models.AccountSummary)
        )
        self.assertEqual(set(select_columns(sql_constant("_LOCK_ACCOUNT_SQL"))), fields_of(models.LockedAccount))

    def test_toda_trava_de_linha_usa_for_update(self) -> None:
        self.assertRegex(sql_constant("_LOCK_ACCOUNT_SQL"), r"(?i)\bFOR UPDATE\b")

    def test_nenhuma_query_interpola_dado_do_cliente(self) -> None:
        """A única interpolação permitida é o fragmento constante `kind_filter` (escolhido pelo código)."""
        for placeholder in re.findall(r"\{(\w+)\}", "\n".join(re.findall(r'"""(.*?)"""', SOURCE, re.S))):
            self.assertEqual(placeholder, "kind_filter")
        for call in re.findall(r"\.format\((.*?)\)", SOURCE):
            self.assertRegex(call, r"^kind_filter=_KIND_FILTER if kind is not None else \"\"$")
        self.assertNotRegex(SOURCE, r'\bf"[^"]*\b(SELECT|UPDATE|INSERT)\b')


if __name__ == "__main__":
    unittest.main()

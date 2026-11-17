"""Empacotamento: cada imagem precisa trazer TODAS as dependências que seu código importa.

Um `import` de terceiros que não esteja no `requirements.txt` do serviço só estoura na
subida do contêiner (`ModuleNotFoundError`) — e passa despercebido em qualquer máquina que
tenha a lib instalada por outro motivo. Estes testes são estáticos (leem o código-fonte).
"""

import ast
import re
import sys
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
COMPOSE = BACKEND.parent.parent / "infra" / "docker-compose.yml"
STDLIB = set(sys.stdlib_module_names)

SERVICES = {
    "auth-service": "auth_service",
    "accounts-api": "accounts_api",
    "payments-service": "payments_service",
}
INTERNAL_ROOTS = {
    "aurora_common": BACKEND / "common",
    "auth_service": BACKEND / "auth-service",
    "accounts_api": BACKEND / "accounts-api",
    "payments_service": BACKEND / "payments-service",
}
# import (módulo de topo) -> distribuição do PyPI. Import novo sem mapeamento faz o teste falhar de propósito.
IMPORT_TO_DIST = {
    "fastapi": "fastapi", "starlette": "starlette", "uvicorn": "uvicorn", "pydantic": "pydantic",
    "pydantic_settings": "pydantic-settings", "asyncmy": "asyncmy", "cryptography": "cryptography",
    "jwt": "pyjwt", "bcrypt": "bcrypt", "httpx": "httpx", "prometheus_client": "prometheus-client",
}


def _module_file(name: str) -> Path | None:
    root = INTERNAL_ROOTS.get(name.split(".")[0])
    if root is None:
        return None
    base = root.joinpath(*name.split("."))
    for candidate in (base.with_suffix(".py"), base / "__init__.py"):
        if candidate.exists():
            return candidate
    return None


def _imports(path: Path):
    for node in ast.walk(ast.parse(path.read_text("utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.module
            yield from (f"{node.module}.{alias.name}" for alias in node.names)  # `from pacote import submodulo`


def import_closure(package: str) -> tuple[set[str], dict[str, set[str]]]:
    """Módulos internos alcançáveis a partir do entrypoint e os imports de terceiros que trazem."""
    seen: set[str] = set()
    third_party: dict[str, set[str]] = {}
    pending = [f"{package}.__main__"]
    while pending:
        module = pending.pop()
        file = _module_file(module)
        if module in seen or file is None:
            continue
        seen.add(module)
        for imported in _imports(file):
            top = imported.split(".")[0]
            if top in INTERNAL_ROOTS:
                if _module_file(imported):
                    pending.append(imported)
            elif top not in STDLIB:
                third_party.setdefault(top, set()).add(module)
    return seen, third_party


def declared_requirements(service: str) -> set[str]:
    names = set()
    for raw in (BACKEND / service / "requirements.txt").read_text("utf-8").splitlines():
        line = raw.split("#")[0].strip()
        if line:
            names.add(re.sub(r"[-_.]+", "-", re.match(r"[A-Za-z0-9_.-]+", line).group(0)).lower())
    return names


class DependencyClosureTests(unittest.TestCase):
    def test_todo_import_de_terceiros_esta_no_requirements_do_servico(self) -> None:
        for service, package in SERVICES.items():
            _, third_party = import_closure(package)
            declared = declared_requirements(service)
            for top, importers in third_party.items():
                with self.subTest(service=service, import_=top):
                    self.assertIn(top, IMPORT_TO_DIST, f"{top} (importado por {sorted(importers)}): inclua no mapa do teste")
                    self.assertIn(
                        IMPORT_TO_DIST[top], declared,
                        f"{service} importa '{top}' ({sorted(importers)}) mas o requirements.txt não declara "
                        f"'{IMPORT_TO_DIST[top]}': a imagem quebraria na subida com ModuleNotFoundError",
                    )

    def test_payments_nao_depende_de_banco_nem_de_jwt_nem_de_bcrypt(self) -> None:
        """Princípio do menor privilégio/menor superfície: ele repassa o token, não o valida."""
        _, third_party = import_closure("payments_service")
        for forbidden in ("psycopg", "psycopg_pool", "asyncmy", "jwt", "bcrypt"):
            self.assertNotIn(forbidden, third_party)
        self.assertNotIn("pyjwt", declared_requirements("payments-service"))

    def test_runtime_nunca_importa_codigo_de_teste(self) -> None:
        for package in SERVICES.values():
            modules, third_party = import_closure(package)
            self.assertFalse({m for m in modules if m.startswith(("tests", "aurora_testing"))})
            self.assertNotIn("aurora_testing", third_party)
            self.assertNotIn("pytest", third_party)

    def test_requirements_tem_versoes_fixadas(self) -> None:
        for service in SERVICES:
            for raw in (BACKEND / service / "requirements.txt").read_text("utf-8").splitlines():
                line = raw.split("#")[0].strip()
                if line:
                    with self.subTest(service=service, line=line):
                        self.assertRegex(line, r"^[A-Za-z0-9_.\-]+(\[[a-z,]+\])?==\d+(\.\d+)*$")


class DockerfileTests(unittest.TestCase):
    def dockerfile(self, service: str) -> str:
        return (BACKEND / service / "Dockerfile").read_text("utf-8")

    def test_todo_copy_aponta_para_arquivo_existente_no_contexto_apps_backend(self) -> None:
        for service in SERVICES:
            for line in self.dockerfile(service).splitlines():
                if line.startswith("COPY "):
                    source = next(arg for arg in line.split()[1:] if not arg.startswith("--"))
                    with self.subTest(service=service, source=source):
                        self.assertTrue((BACKEND / source).exists(), f"{service}: COPY {source} não existe")

    def test_imagem_traz_a_lib_comum_e_o_pacote_mas_nunca_helpers_de_teste(self) -> None:
        for service, package in SERVICES.items():
            text = self.dockerfile(service)
            with self.subTest(service=service):
                self.assertIn("COPY --chown=0:0 common/aurora_common ./aurora_common", text)
                self.assertIn(f"COPY --chown=0:0 {service}/{package} ./{package}", text)
                self.assertIn(f"RUN chmod -R u=rwX,go=rX /app/aurora_common /app/{package}", text)
                self.assertNotIn("aurora_testing", text)

    def test_cmd_executa_o_pacote_do_servico_sem_root(self) -> None:
        for service, package in SERVICES.items():
            text = self.dockerfile(service)
            with self.subTest(service=service):
                self.assertIn(f'CMD ["python", "-m", "{package}"]', text)
                self.assertTrue((BACKEND / service / package / "__main__.py").exists())
                self.assertRegex(text, r"(?m)^USER app$")       # sem privilégios de root
                self.assertRegex(text, r"(?m)^FROM python:3\.12-slim$")
                self.assertIn("PYTHONPATH=/app", text)

    def test_compose_constroi_com_o_contexto_e_o_dockerfile_certos(self) -> None:
        if not COMPOSE.exists():
            self.skipTest("infra/docker-compose.yml fora do contexto (ex.: imagem de testes)")
        text = COMPOSE.read_text("utf-8")
        for service in SERVICES:
            with self.subTest(service=service):
                self.assertRegex(text, rf"context: \.\./apps/backend\n\s+dockerfile: {service}/Dockerfile")

    def test_compose_nao_entrega_o_segredo_do_jwt_ao_payments(self) -> None:
        if not COMPOSE.exists():
            self.skipTest("infra/docker-compose.yml fora do contexto (ex.: imagem de testes)")
        block = re.search(r"(?ms)^  payments-service:.*?(?=^  \S)", COMPOSE.read_text("utf-8")).group(0)
        self.assertNotIn("JWT_SECRET", block)


if __name__ == "__main__":
    unittest.main()

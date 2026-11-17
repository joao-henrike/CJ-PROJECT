#!/usr/bin/env python3
"""Generate and check the complete tracked-file tree and inventory (stdlib only)."""
import argparse
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BEGIN = "<!-- CJ-INVENTORY:BEGIN -->"
END = "<!-- CJ-INVENTORY:END -->"
TARGET = ROOT / "docs/referencia/inventario-de-arquivos.md"


def render(files):
    files = sorted(set(files))
    dirs = {"/".join(p.split("/")[:i]) for p in files for i in range(1, len(p.split("/")))}

    def children(prefix):
        n = len(prefix.split("/")) if prefix else 0
        items = {"/".join(p.split("/")[:n + 1]) for p in files
                 if not prefix or p.startswith(prefix + "/")}
        return sorted(items, key=lambda p: (p not in dirs, p))

    def bullet(p, depth):
        suffix = "/" if p in dirs else ""
        return "  " * depth + f"- [{p.split('/')[-1]}{suffix}]({p}{suffix})"

    def walk(prefix, depth):
        lines = []
        for p in children(prefix):
            lines.append(bullet(p, depth))
            if p in dirs:
                lines.extend(walk(p, depth + 1))
        return lines

    block = (f"{BEGIN}\n\n**{len(files)} arquivos versionados · {len(dirs)} diretórios**\n\n"
             "Árvore integral gerada a partir dos arquivos rastreados pelo Git. Expanda as áreas para navegar.\n\n")
    for p in children(""):
        if p in dirs:
            block += (f"<details>\n<summary><strong>{p}/</strong></summary>\n\n"
                      + bullet(p, 0) + "\n" + "\n".join(walk(p, 1)) + "\n\n</details>\n\n")
        else:
            block += bullet(p, 0) + "\n"
    block += "\n" + END
    inventory = ("# Inventário integral de arquivos versionados\n\n"
                 "[Projeto e árvore expansível](../../README.md) · [Central de documentação](../README.md)\n\n"
                 "Gerado por " + chr(96) + "scripts/generate-doc-inventory.py" + chr(96) +
                 " a partir de " + chr(96) + "git ls-files" + chr(96) +
                 ". Inclui arquivos rastreados, não volumes, segredos locais ou artefatos ignorados.\n\n"
                 f"**{len(files)} arquivos · {len(dirs)} diretórios**\n\n"
                 + "\n".join(f"- [{chr(96)}{p}{chr(96)}](../../{p})" for p in files) + "\n")
    return block, inventory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    # New paths must be staged (git add) before generation.
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    files = [p.decode("utf-8") for p in raw.split(b"\0") if p]
    # GitHub prefers .github/README over the root README on the repository home.
    if any(p.lower() in {'.github/readme', '.github/readme.md', '.github/readme.rst', '.github/readme.txt', '.github/readme.adoc'} for p in files):
        raise SystemExit('FAIL: .github README shadows the project home; use .github/CI.md')
    block, inventory = render(files)
    readme = ROOT / "README.md"
    old = readme.read_text(encoding="utf-8")
    if old.count(BEGIN) != 1 or old.count(END) != 1:
        raise SystemExit("FAIL: inventory markers missing or duplicated")
    a, b = old.index(BEGIN), old.index(END) + len(END)
    wanted = old[:a] + block + old[b:]
    if args.check:
        if wanted != old or TARGET.read_text(encoding="utf-8") != inventory:
            raise SystemExit("FAIL: outdated inventory; stage new files and run generator")
        print(f"PASS: {len(set(files))} tracked paths documented")
        return
    readme.write_text(wanted, encoding="utf-8")
    TARGET.write_text(inventory, encoding="utf-8")
    print("PASS: inventory regenerated")


if __name__ == "__main__":
    main()

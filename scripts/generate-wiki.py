#!/usr/bin/env python3
"""Build or publish the CJ Bank GitHub Wiki from a committed source snapshot.

No tokens, external Python packages, public visibility changes or force pushes.
Publishing requires an initialized native Wiki and the user's ordinary Git access.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/joao-henrike/CJ-PROJECT"
WIKI = REPO + "/wiki"
REMOTE = REPO + ".wiki.git"
MARK = "<!-- CJ-BANK-WIKI: generated; edit the source repository -->"
MANIFEST = ".cjbank-wiki-manifest.json"
SECTIONS = [
    ("instalacao", "01-Instalacao", "Instalação e primeiro acesso", "Requisitos, clone, ambiente, HTTPS, autenticação externa e mobile."),
    ("arquitetura", "02-Arquitetura", "Arquitetura de sistemas", "Microsserviços, topologia, fluxos, dependências e Kubernetes de referência."),
    ("aplicacao", "03-Aplicacao", "Aplicação e APIs", "Frontend, mobile, Auth, Accounts, Payments, Pix fictício e cartões."),
    ("dados", "04-Dados", "Dados e integridade", "MariaDB, PostgreSQL do Zabbix, schema, índices e consistência."),
    ("seguranca", "05-Seguranca", "Cibersegurança", "Fronteiras, hardening, autorização, TLS e PQC experimental."),
    ("escalabilidade", "06-Escalabilidade", "Engenharia de desempenho", "Réplicas, concorrência, pools, filas, cache HTTP e autoscaling."),
    ("observabilidade", "07-Observabilidade", "Observabilidade", "Prometheus, Grafana, Zabbix, Alloy, Loki, alertas e MITRE."),
    ("operacao", "08-Operacao", "Operação e manutenção", "Inicialização, atualização, troubleshooting e automação."),
    ("runbooks", "09-Runbooks", "Runbooks operacionais", "Procedimentos controlados de manutenção, backup e validação."),
    ("playbooks", "10-Playbooks", "Playbooks de incidentes", "Triagem, resposta, recuperação e comunicação."),
    ("qualidade", "11-Qualidade", "Qualidade e CI/CD", "Testes, contratos, integração, validações e rastreabilidade."),
    ("referencia", "12-Referencia", "Referência técnica", "Catálogos, inventário, versões, módulos, APIs e configuração."),
    ("diagrams", "13-Diagramas", "Atlas visual", "Diagramas SVG e fontes Draw.io da arquitetura."),
    ("historico", "14-Historico", "Histórico e decisões", "Decisões arquiteturais, mudanças e links para evidências datadas."),
    ("roadmap", "15-Roadmap", "Roadmap e limites", "Evoluções futuras distinguidas do que está implementado."),
]
HISTORY = {"docs/historico/README.md", "docs/historico/changelog.md",
           "docs/historico/decisoes-arquiteturais.md"}
FENCE = re.compile(r"^\s*(?:\x60{3,}|~{3,})")
INLINE_LINK = re.compile(r"(!?\[[^\]\n]+\]\()(<[^>\n]+>|[^)\s]+)(?=[)\s])")
HTML_LINK = re.compile(r"""((?:href|src)=["'])([^"']+)(["'])""", re.I)


def git(*args, cwd=ROOT, binary=False):
    out = subprocess.check_output(["git", *args], cwd=cwd)
    return out if binary else out.decode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def slug(s):
    return re.sub(r"[^A-Za-z0-9-]+", "-", s.replace("_", "-")).strip("-")


def page_url(name):
    return WIKI + "/" + quote(name, safe="-")


def source_url(sha, path, files):
    kind = "blob" if path in files else "tree"
    return REPO + "/" + kind + "/" + sha + ("/" + quote(path, safe="/") if path else "")


def build():
    sha = git("rev-parse", "HEAD").strip()
    paths = set(git("ls-tree", "-r", "--name-only", "-z", sha).split("\0")) - {""}
    read = lambda p: git("show", sha + ":" + p, binary=True)
    mapping = {"docs/README.md": "Home", "README.md": "Home", "docs/wiki/Home.md.in": "Home"}
    groups = {}
    for folder, prefix, title, desc in SECTIONS:
        items = []
        for p in sorted(paths):
            if not p.startswith("docs/" + folder + "/") or not p.endswith(".md"):
                continue
            if folder == "historico" and p not in HISTORY:
                continue
            rel = p[len("docs/" + folder + "/"):-3]
            parts = rel.split("/")
            if parts[-1].lower() == "readme":
                parts.pop()
            name = prefix + ("-" + "-".join(slug(x) for x in parts) if parts else "")
            if name in mapping.values():
                raise RuntimeError("duplicate Wiki page name: " + name)
            mapping[p] = name
            items.append((p, name))
        if ("docs/" + folder + "/README.md", prefix) not in items:
            raise RuntimeError("missing section index: " + folder)
        groups[folder] = items

    images = {"assets/cj-bank-banner.jpg": "cjbank-media/cj-bank-banner.jpg"}
    images.update({p: "cjbank-media/" + p.rsplit("/", 1)[-1] for p in paths
                   if p.startswith("docs/diagrams/") and p.endswith(".svg")})
    for p in images:
        if p not in paths:
            raise RuntimeError("missing artwork: " + p)

    # Old documentation paths remain redirects. Resolve them to the actual Wiki
    # destination when present, otherwise use the immutable source revision.
    aliases = {}
    for p in sorted(paths):
        if p.startswith("docs/") and p.count("/") == 1 and p.endswith(".md") and p != "docs/README.md":
            body = read(p).decode("utf-8")
            if body.startswith("# Documento reorganizado"):
                m = INLINE_LINK.search(body)
                if m:
                    target = posixpath.normpath(posixpath.join(posixpath.dirname(p), m.group(2)))
                    aliases[p] = target

    def rewrite(body, source):
        def target(raw, media=False):
            raw = raw.strip("<>")
            if raw.startswith("#") or raw.startswith("//"):
                return raw
            u = urlsplit(raw)
            if u.scheme or u.netloc or not u.path:
                return raw
            p = posixpath.normpath(unquote(u.path).lstrip("/") if u.path.startswith("/") else
                                   posixpath.join(posixpath.dirname(source), unquote(u.path)))
            if p == ".":
                p = ""
            if p.startswith("../") or p == "..":
                return raw
            resolved = aliases.get(p, p)
            suffix = ("?" + u.query if u.query else "") + ("#" + u.fragment if u.fragment else "")
            if media and resolved in images:
                return images[resolved] + suffix
            if resolved in mapping:
                # Root README section anchors refer to actual repository headings,
                # not to the differently structured Wiki home.
                if resolved in {"README.md", "docs/README.md"} and u.fragment:
                    return source_url(sha, resolved, paths) + suffix
                return page_url(mapping[resolved]) + suffix
            return source_url(sha, resolved, paths) + suffix

        result = []
        fence = None
        for line in body.splitlines():
            m = FENCE.match(line)
            if m:
                marker = m.group().strip()
                if fence is None:
                    fence = marker
                elif marker[0] == fence[0] and len(marker) >= len(fence):
                    fence = None
                result.append(line)
                continue
            if fence is not None:
                result.append(line)
                continue
            line = INLINE_LINK.sub(lambda m: m.group(1) + target(m.group(2), m.group(1).startswith("!")), line)
            line = HTML_LINK.sub(lambda m: m.group(1) + target(m.group(2), m.group(1).lower().startswith("src")) + m.group(3), line)
            result.append(line)
        return "\n".join(result).strip() + "\n"

    output = {}
    def put(path, content):
        output[path] = content.encode("utf-8") if isinstance(content, str) else content

    for folder, prefix, title, desc in SECTIONS:
        items = groups[folder]
        for p, name in items:
            body = rewrite(read(p).decode("utf-8"), p)
            nav = "[Home](" + page_url("Home") + ") · [" + title + "](" + page_url(prefix) + ")"
            note = "| [Fonte versionada](" + source_url(sha, p, paths) + ")"
            # Preserve the maintained source page and original headings/anchors.
            extra = ""
            if name == prefix:
                lines = []
                for _, other in items:
                    if other != name:
                        lines.append("- [" + other[len(prefix)+1:].replace("-", " ").capitalize() + "](" + page_url(other) + ")")
                if lines:
                    extra = "\n## Todas as páginas desta área\n\n" + "\n".join(lines) + "\n"
            if name == "13-Diagramas":
                extra += "\n## Atlas visual\n"
                for src, asset in sorted(images.items()):
                    if src.startswith("docs/diagrams/"):
                        extra += "\n### " + Path(src).stem.replace("-", " ").capitalize() + "\n\n![" + Path(src).stem + "](" + asset + ")\n"
            put(name + ".md", MARK + "\n\n" + nav + " " + note + "\n\n" + body + extra)

    count = 1 + sum(len(v) for v in groups.values())
    nav = "\n".join("| [" + title + "](" + page_url(prefix) + ") | " + desc + " |"
                    for _, prefix, title, desc in SECTIONS)
    home = read("docs/wiki/Home.md.in").decode("utf-8")
    for key, value in {"PAGES": str(count), "SECTIONS": str(len(SECTIONS)), "FILES": str(len(paths)),
                       "WIKI": WIKI, "REPO": REPO, "SHA": sha, "SHORT_SHA": sha[:12],
                       "NAV_TABLE": nav}.items():
        home = home.replace("{{" + key + "}}", value)
    if re.search(r"\{\{[A-Z_]+\}\}", home):
        raise RuntimeError("unexpanded Home template token")
    put("Home.md", MARK + "\n\n" + home)
    sidebar = MARK + "\n\n### CJ BANK\n\n[Home](" + page_url("Home") + ")\n\n"
    for _, prefix, title, _ in SECTIONS:
        sidebar += "- [" + title + "](" + page_url(prefix) + ")\n"
    sidebar += "\n---\n\n[Repositório](" + REPO + ") · [Actions](" + REPO + "/actions)\n"
    put("_Sidebar.md", sidebar)
    put("_Footer.md", MARK + "\n\n---\n\n**CJ BANK · Engineering Knowledge Base** · [Home](" +
        page_url("Home") + ") · [Fonte " + sha[:12] + "](" + REPO + "/commit/" + sha +
        ") · Laboratório acadêmico fictício.\n")
    for src, dest in images.items():
        put(dest, read(src))

    for name, data in output.items():
        if not name.endswith(".md"):
            continue
        for link in re.findall(re.escape(WIKI) + r"/([A-Za-z0-9%-]+)", data.decode("utf-8")):
            if unquote(link) + ".md" not in output:
                raise RuntimeError("unresolved Wiki link in " + name + ": " + link)
    manifest = {"source": sha, "pages": count, "files": {p: digest(data) for p, data in sorted(output.items())}}
    put(MANIFEST, json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return output, count, sha


def safe_path(root, name):
    p = Path(name)
    if p.is_absolute() or ".." in p.parts or ".git" in p.parts:
        raise RuntimeError("unsafe generated path: " + name)
    target = root / p
    if any(q.is_symlink() for q in [target, *target.parents] if q != root.parent):
        raise RuntimeError("refusing symlink path: " + str(target))
    return target


def write_export(root, output):
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        raise RuntimeError("export directory must be empty")
    root.mkdir(parents=True, exist_ok=True)
    for name, data in output.items():
        target = safe_path(root, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def wiki_remote(transport):
    if transport == "auto":
        try:
            origin = git("remote", "get-url", "origin").strip()
        except subprocess.CalledProcessError:
            origin = ""
        transport = "ssh" if origin.startswith(("git@github.com:", "ssh://git@github.com/")) else "https"
    return ("git@github.com:joao-henrike/CJ-PROJECT.wiki.git"
            if transport == "ssh" else REMOTE)


def publish(output, sha, replace_home, transport):
    remote = wiki_remote(transport)
    with tempfile.TemporaryDirectory(prefix="cjbank-wiki-") as tmp:
        clone = Path(tmp) / "wiki"
        try:
            subprocess.run(["git", "clone", remote, str(clone)], check=True)
        except subprocess.CalledProcessError:
            raise SystemExit(
                "FAIL: nao foi possivel clonar a Wiki. Salve Home na interface GitHub, "
                "confirme acesso ao repositorio privado e suporte a Wiki no plano. "
                "Use --transport ssh se sua chave GitHub estiver configurada, "
                "ou --transport https apos autenticar o Git."
            ) from None
        branch = git("symbolic-ref", "--short", "HEAD", cwd=clone).strip()
        old_manifest = safe_path(clone, MANIFEST)
        previous = json.loads(old_manifest.read_text())["files"] if old_manifest.exists() else {}
        if not isinstance(previous, dict):
            raise RuntimeError("unexpected existing Wiki manifest")
        conflicts = []
        for name in set(output) | set(previous):
            p = safe_path(clone, name)
            if not p.exists() or name == MANIFEST:
                continue
            if not p.is_file():
                conflicts.append(name)
                continue
            now = digest(p.read_bytes())
            if (name in output and now == digest(output[name])) or previous.get(name) == now:
                continue
            if name == "Home.md" and replace_home and name not in previous:
                continue
            conflicts.append(name)
        if conflicts:
            raise RuntimeError("manual/existing Wiki content would be overwritten; review first: " +
                               ", ".join(sorted(conflicts)))
        for name in previous.keys() - output.keys():
            p = safe_path(clone, name)
            if p.exists():
                p.unlink()
        for name, data in output.items():
            p = safe_path(clone, name)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        subprocess.run(["git", "add", "--all"], cwd=clone, check=True)
        if not git("status", "--porcelain", cwd=clone).strip():
            print("Wiki already synchronized.")
            return
        subprocess.run(["git", "commit", "-m", "docs: synchronize CJ Bank Wiki from " + sha[:12]], cwd=clone, check=True)
        subprocess.run(["git", "push", "origin", "HEAD:" + branch], cwd=clone, check=True)
        print("Published Wiki:", WIKI)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--output", type=Path, help="export to an empty local directory")
    modes.add_argument("--publish", action="store_true", help="clone and push native Wiki using existing Git credentials")
    modes.add_argument("--check", action="store_true", help="generate in memory and validate internal Wiki links")
    parser.add_argument("--replace-home", action="store_true", help="allow replacing only the initial unmanaged Home.md")
    parser.add_argument("--transport", choices=("auto", "ssh", "https"), default="auto",
                        help="Wiki Git transport; auto follows the project origin")
    args = parser.parse_args()
    if args.replace_home and not args.publish:
        parser.error("--replace-home requires --publish")
    output, pages, sha = build()
    print(f"PASS: {pages} content pages, sidebar, footer, artwork and manifest; source {sha[:12]}")
    if args.output:
        write_export(args.output.resolve(), output)
        print("Exported:", args.output.resolve())
    elif args.publish:
        publish(output, sha, args.replace_home, args.transport)


if __name__ == "__main__":
    main()

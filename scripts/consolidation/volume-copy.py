#!/usr/bin/env python3
"""Copy only quiesced, project-approved local volumes; verify contents and metadata."""
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys

def manifest(root):
    result = {}
    def visit(p):
        st = p.lstat()
        key = str(p.relative_to(root))
        kind = stat.S_IFMT(st.st_mode)
        value = None
        if stat.S_ISREG(st.st_mode):
            h = hashlib.sha256()
            with p.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024*1024), b""):
                    h.update(chunk)
            value = h.hexdigest()
        elif stat.S_ISLNK(st.st_mode):
            value = os.readlink(p)
            if os.path.isabs(value) or ".." in Path(value).parts:
                raise ValueError("unsafe symlink")
        elif not stat.S_ISDIR(st.st_mode):
            raise ValueError("unsupported special file")
        # GNU tar preserves mtime at nanosecond precision with pax format.
        result[key] = (kind, stat.S_IMODE(st.st_mode), st.st_uid, st.st_gid, st.st_mtime_ns, value)
        if stat.S_ISDIR(st.st_mode):
            for child in sorted(p.iterdir()):
                visit(child)
    visit(root)
    return result

def main():
    src, dst = Path("/source"), Path("/target")
    if any(dst.iterdir()):
        raise ValueError("destination not empty")
    before = manifest(src)
    # Neither path is host root; both are explicitly mounted Docker volumes.
    producer = subprocess.Popen(["tar","--format=pax","--numeric-owner","-C",str(src),"-cpf","-","."],stdout=subprocess.PIPE)
    try:
        consumer = subprocess.run(["tar","--numeric-owner","--same-owner","--same-permissions","--delay-directory-restore","-C",str(dst),"-xpf","-"],stdin=producer.stdout)
    finally:
        producer.stdout.close()
        rc = producer.wait()
    if rc or consumer.returncode:
        raise RuntimeError("tar copy failed")
    if before != manifest(src) or before != manifest(dst):
        raise ValueError("content or ownership/mode/mtime mismatch")
    print("PASS: quiesced volume copy, entries:",len(before),"SHA-256 and metadata match")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("FAIL volume copy:",type(exc).__name__,file=sys.stderr)
        sys.exit(1)

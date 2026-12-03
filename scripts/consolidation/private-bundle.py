#!/usr/bin/env python3
"""Versioned, authenticated private recovery bundle. Never prints plaintext."""
import base64
import json
import os
from pathlib import Path
import re
import stat
import sys

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

MAGIC=b"CJBANK-PRIVATE-V1\x00"
MAX=4*1024*1024
REQUIRED={"infra/.env","infra/.local-ca/ca.crt","infra/.local-ca/ca.key",
          "infra/.local-ca/server.crt","infra/.local-ca/server.key",
          "mitre_webhook_secret/mitre-token","postgres_monitor_secret/postgres-password"}
OPTIONAL={"infra/.local-ca/ca.srl","infra/.local-ca/server.csr","infra/.local-ca/leaf.ext"}
SOURCES={"infra/.env":Path("/private/env")}
for folder, mount in (("infra/.local-ca","/private/ca"),("mitre_webhook_secret","/private/mitre"),("postgres_monitor_secret","/private/pg")):
    for name in REQUIRED|OPTIONAL:
        if name.startswith(folder+"/"):
            SOURCES[name]=Path(mount)/name.rsplit("/",1)[1]

def read_file(p):
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as f:
        before=os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size>MAX:
            raise ValueError("invalid source file")
        data=f.read(MAX+1)
        after=os.fstat(f.fileno())
        if len(data)>MAX or (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns):
            raise ValueError("source changed")
    return {"data":base64.b64encode(data).decode("ascii"),"mode":stat.S_IMODE(before.st_mode),"uid":before.st_uid,"gid":before.st_gid}

def capture():
    for folder,mount in (("infra/.local-ca","/private/ca"),("mitre_webhook_secret","/private/mitre"),("postgres_monitor_secret","/private/pg")):
        entries={folder+"/"+p.name for p in Path(mount).iterdir()}
        if not entries <= REQUIRED|OPTIONAL:
            raise ValueError("unclassified private files")
    out={k:read_file(p) for k,p in SOURCES.items() if k in REQUIRED or p.exists() or p.is_symlink()}
    dirs={}
    for name,mount in (("infra/.local-ca","/private/ca"),("mitre_webhook_secret","/private/mitre"),("postgres_monitor_secret","/private/pg")):
        s=Path(mount).lstat()
        if not stat.S_ISDIR(s.st_mode):
            raise ValueError("invalid directory")
        dirs[name]={"mode":stat.S_IMODE(s.st_mode),"uid":s.st_uid,"gid":s.st_gid}
    return {"version":1,"files":out,"directories":dirs}

def validate(obj):
    if obj["version"]!=1 or not REQUIRED<=obj["files"].keys()<=REQUIRED|OPTIONAL:
        raise ValueError("file inventory mismatch")
    if set(obj["directories"])!={"infra/.local-ca","mitre_webhook_secret","postgres_monitor_secret"}:
        raise ValueError("directory inventory mismatch")
    for item in list(obj["files"].values())+list(obj["directories"].values()):
        if not all(isinstance(item[k],int) and item[k]>=0 for k in ("mode","uid","gid")) or item["mode"]>0o7777:
            raise ValueError("invalid metadata")
    data={k:base64.b64decode(v["data"],validate=True) for k,v in obj["files"].items()}
    if any(not v for k,v in data.items() if k in REQUIRED):
        raise ValueError("empty required file")
    for k in ("mitre_webhook_secret/mitre-token","postgres_monitor_secret/postgres-password"):
        if not re.fullmatch(rb"[0-9a-f]{64}",data[k].strip()):
            raise ValueError("invalid internal credential format")
    for prefix in ("ca","server"):
        root="infra/.local-ca/"+prefix
        cert=x509.load_pem_x509_certificate(data[root+".crt"])
        key=serialization.load_pem_private_key(data[root+".key"],password=None)
        fmt=serialization.PublicFormat.SubjectPublicKeyInfo
        enc=serialization.Encoding.DER
        if key.public_key().public_bytes(enc,fmt)!=cert.public_key().public_bytes(enc,fmt):
            raise ValueError("certificate/key mismatch")
        if prefix=="ca":
            ca=cert
        else:
            cert.verify_directly_issued_by(ca)
    return len(data)

def derive(password,salt):
    return Scrypt(salt=salt,length=32,n=2**17,r=8,p=1).derive(password)

def unlock(blob,password):
    if len(blob)>MAX+128 or not blob.startswith(MAGIC) or len(blob)<len(MAGIC)+44:
        raise ValueError("invalid bundle")
    offset=len(MAGIC)
    salt=blob[offset:offset+16]
    nonce=blob[offset+16:offset+28]
    aad=blob[:offset+28]
    return json.loads(AESGCM(derive(password,salt)).decrypt(nonce,blob[offset+28:],aad))

def main():
    password=sys.stdin.buffer.readline(4097).rstrip(b"\n")
    if not 16<=len(password)<=4096:
        raise ValueError("passphrase length")
    mode=sys.argv[1]
    if mode=="seal":
        obj=capture()
        count=validate(obj)
        if capture()!=obj:
            raise ValueError("private inputs changed")
        raw=json.dumps(obj,sort_keys=True,separators=(",",":")).encode()
        if len(raw)>MAX:
            raise ValueError("bundle size")
        salt,nonce=os.urandom(16),os.urandom(12)
        aad=MAGIC+salt+nonce
        blob=aad+AESGCM(derive(password,salt)).encrypt(nonce,raw,aad)
        if unlock(blob,password)!=obj:
            raise ValueError("round-trip failed")
        sys.stdout.buffer.write(blob)
        sys.stdout.buffer.flush()
        print(f"PASS: {count} private files; authenticated encryption and in-memory round-trip",file=sys.stderr)
    elif mode=="verify":
        with Path("/bundle").open("rb") as f:
            blob=f.read(MAX+129)
        count=validate(unlock(blob,password))
        print(f"PASS: authenticated bundle decrypted in memory; {count} files, certificate pairs and internal credential formats")
    else:
        raise ValueError("unknown mode")
    return 0

if __name__=="__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("FAIL private bundle:",type(exc).__name__,file=sys.stderr)
        sys.exit(1)

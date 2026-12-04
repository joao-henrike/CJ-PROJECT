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
OPTIONAL={"infra/.local-ca/ca.srl","infra/.local-ca/server.csr","infra/.local-ca/leaf.ext",
          # Historical environment snapshot: opaque private data, never activated automatically.
          "infra/.local-ca/env-before-local-cjbank.bak"}
SOURCES={"infra/.env":Path("/private/env")}
for folder, mount in (("infra/.local-ca","/private/ca"),("mitre_webhook_secret","/private/mitre"),("postgres_monitor_secret","/private/pg")):
    for name in REQUIRED|OPTIONAL:
        if name.startswith(folder+"/"):
            SOURCES[name]=Path(mount)/name.rsplit("/",1)[1]

class PrivateCheckError(ValueError):
    """Only fixed, non-secret diagnostic codes may be emitted."""

def checked(stage, fn, *args):
    try:
        return fn(*args)
    except PrivateCheckError:
        raise
    except Exception as exc:
        raise PrivateCheckError(stage) from exc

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

def empty_pg_init_temp(folder, path):
    # The initializer uses mktemp /secrets/.password.XXXXXX.
    # Never ignore nonempty files, symlinks, or files with unexpected modes.
    if folder != "postgres_monitor_secret" or not re.fullmatch(r"\.password\.[A-Za-z0-9]{6}",path.name):
        return False
    info=path.lstat()
    return (stat.S_ISREG(info.st_mode) and info.st_size==0
            and stat.S_IMODE(info.st_mode)==0o600 and info.st_nlink==1)

def capture():
    for folder,mount in (("infra/.local-ca","/private/ca"),("mitre_webhook_secret","/private/mitre"),("postgres_monitor_secret","/private/pg")):
        unknown=[]
        for p in Path(mount).iterdir():
            if folder+"/"+p.name in REQUIRED|OPTIONAL:
                continue
            if not empty_pg_init_temp(folder,p):
                unknown.append(p)
        if unknown:
            # Report only the fixed source category and count, never unknown names.
            raise PrivateCheckError("UNCLASSIFIED_FILES:"+folder+":"+str(len(unknown)))
    out={k:checked("READ_SOURCE:"+k,read_file,p) for k,p in SOURCES.items() if k in REQUIRED or p.exists() or p.is_symlink()}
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
            raise PrivateCheckError("CREDENTIAL_FORMAT:"+k)
    for prefix in ("ca","server"):
        root="infra/.local-ca/"+prefix
        cert=checked("CERT_PARSE:"+prefix,x509.load_pem_x509_certificate,data[root+".crt"])
        key=checked("KEY_PARSE:"+prefix,serialization.load_pem_private_key,data[root+".key"],None)
        fmt=serialization.PublicFormat.SubjectPublicKeyInfo
        enc=serialization.Encoding.DER
        if key.public_key().public_bytes(enc,fmt)!=cert.public_key().public_bytes(enc,fmt):
            raise PrivateCheckError("CERT_KEY_MISMATCH:"+prefix)
        if prefix=="ca":
            ca=cert
        else:
            checked("SERVER_ISSUER_OR_SIGNATURE",cert.verify_directly_issued_by,ca)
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

def restore_test(obj):
    root=Path("/restore")
    if not root.is_dir() or any(root.iterdir()):
        raise PrivateCheckError("RESTORE_ROOT_NOT_EMPTY")
    # Only the fixed validated relative paths are used. No live mounts.
    for name in obj["directories"]:
        (root/name).mkdir(parents=True,mode=0o700)
    (root/"infra").mkdir(mode=0o700,exist_ok=True)
    for name,item in obj["files"].items():
        p=root/name
        with os.fdopen(os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),"wb") as f:
            f.write(base64.b64decode(item["data"],validate=True))
            os.fchown(f.fileno(),item["uid"],item["gid"])
            os.fchmod(f.fileno(),item["mode"])
    for name,item in obj["directories"].items():
        p=root/name
        os.chown(p,item["uid"],item["gid"],follow_symlinks=False)
        os.chmod(p,item["mode"])
    recovered={"version":1,"files":{},"directories":{}}
    for name in obj["files"]:
        recovered["files"][name]=checked("RESTORED_FILE:"+name,read_file,root/name)
    for name in obj["directories"]:
        s=(root/name).lstat()
        if not stat.S_ISDIR(s.st_mode):
            raise PrivateCheckError("RESTORED_DIRECTORY_TYPE")
        recovered["directories"][name]={"mode":stat.S_IMODE(s.st_mode),"uid":s.st_uid,"gid":s.st_gid}
    if recovered!=obj:
        raise PrivateCheckError("RESTORED_CONTENT_OR_METADATA")
    count=checked("RESTORED_VALIDATE",validate,recovered)
    # Exercise the expected reader of both internal credential volumes.
    for name in ("mitre_webhook_secret/mitre-token","postgres_monitor_secret/postgres-password"):
        f=recovered["files"][name]
        d=recovered["directories"][name.split("/")[0]]
        if (f["uid"],f["gid"],f["mode"])!=(0,65534,0o440) or (d["uid"],d["gid"],d["mode"])!=(0,65534,0o750):
            raise PrivateCheckError("CREDENTIAL_PERMISSIONS:"+name)
    print(f"PASS: {count} files restored in isolated tmpfs; exact bytes, UID, GID, modes and certificate validation")
    print("PASS: internal credential file and directory permission contracts")

def restored_tls_test(obj):
    import ssl
    restore_test(obj)
    ca=Path("/restore/infra/.local-ca")
    server=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.minimum_version=ssl.TLSVersion.TLSv1_3
    server.load_cert_chain(str(ca/"server.crt"),str(ca/"server.key"))
    client=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    client.minimum_version=ssl.TLSVersion.TLSv1_3
    client.load_verify_locations(cafile=str(ca/"ca.crt"))
    ci,co,si,so=(ssl.MemoryBIO() for _ in range(4))
    c=client.wrap_bio(ci,co,server_side=False,server_hostname="localhost")
    s=server.wrap_bio(si,so,server_side=True)
    done=[False,False]
    for _ in range(32):
        for i,peer in enumerate((c,s)):
            if not done[i]:
                try:
                    peer.do_handshake()
                    done[i]=True
                except ssl.SSLWantReadError:
                    pass
        if co.pending: si.write(co.read())
        if so.pending: ci.write(so.read())
        if all(done): break
    if not all(done) or c.version()!="TLSv1.3" or s.version()!="TLSv1.3":
        raise PrivateCheckError("TLS_HANDSHAKE")
    payload=b"CJBANK restore diagnostic"
    c.write(payload)
    si.write(co.read())
    if s.read(len(payload))!=payload:
        raise PrivateCheckError("TLS_PAYLOAD")
    print("PASS: restored original CA and leaf completed verified TLS 1.3 localhost handshake and encrypted round-trip using memory BIO")
    print("LIMIT: Python/OpenSSL TLS test, not live Nginx, browser trust or hybrid ML-KEM negotiation")

def inspect_inputs():
    obj=checked("CAPTURE",capture)
    count=checked("VALIDATE",validate,obj)
    if checked("RECAPTURE",capture)!=obj:
        raise PrivateCheckError("INPUTS_CHANGED")
    return obj,count

def main():
    mode=sys.argv[1]
    if mode=="diagnose":
        obj,count=inspect_inputs()
        print(f"PASS: {count} private files; inventory, credential formats, certificate pairs and issuer verified")
        # Exercise exactly the production KDF and AEAD using random test material.
        salt,nonce=os.urandom(16),os.urandom(12)
        key=checked("SCRYPT_SELFTEST",derive,os.urandom(32),salt)
        cipher=AESGCM(key)
        sample=b"cjbank selftest"
        if cipher.decrypt(nonce,cipher.encrypt(nonce,sample,MAGIC),MAGIC)!=sample:
            raise PrivateCheckError("AEAD_SELFTEST")
        print("PASS: local Scrypt/AES-GCM self-test; no private data exported")
        return 0
    password=sys.stdin.buffer.readline(4097).rstrip(b"\n")
    if not 16<=len(password)<=4096:
        raise PrivateCheckError("PASSPHRASE_LENGTH")
    if mode=="seal":
        obj,count=inspect_inputs()
        raw=json.dumps(obj,sort_keys=True,separators=(",",":")).encode()
        if len(raw)>MAX:
            raise ValueError("bundle size")
        salt,nonce=os.urandom(16),os.urandom(12)
        aad=MAGIC+salt+nonce
        key=checked("SCRYPT_SEAL",derive,password,salt)
        blob=aad+checked("AEAD_SEAL",AESGCM(key).encrypt,nonce,raw,aad)
        if checked("ROUND_TRIP",unlock,blob,password)!=obj:
            raise ValueError("round-trip failed")
        sys.stdout.buffer.write(blob)
        sys.stdout.buffer.flush()
        print(f"PASS: {count} private files; authenticated encryption and in-memory round-trip",file=sys.stderr)
    elif mode in ("verify","restore-test","tls-test"):
        with Path("/bundle").open("rb") as f:
            blob=f.read(MAX+129)
        obj=checked("AUTHENTICATE_BUNDLE",unlock,blob,password)
        count=checked("VERIFY_PAYLOAD",validate,obj)
        if mode=="tls-test":
            checked("RESTORED_TLS",restored_tls_test,obj)
        elif mode=="restore-test":
            checked("RESTORE_TEST",restore_test,obj)
        else:
            print(f"PASS: authenticated bundle decrypted in memory; {count} files, certificate pairs and internal credential formats")
    else:
        raise ValueError("unknown mode")
    return 0

if __name__=="__main__":
    try:
        sys.exit(main())
    except PrivateCheckError as exc:
        print("FAIL private bundle:",str(exc),file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print("FAIL private bundle: unexpected",type(exc).__name__,file=sys.stderr)
        sys.exit(1)

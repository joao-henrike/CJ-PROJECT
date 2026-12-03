"""Streaming authenticated encryption of the three verified backup sets.
No plaintext capsule on disk, no arbitrary paths, no external transfer."""
import hashlib
import io
import os
from pathlib import Path
import sys
import tarfile
from cryptography.hazmat.primitives.ciphers import Cipher,algorithms,modes
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

MAGIC=b"CJBANK-RECOVERY-CAPSULE-V1\x00"
CHUNK=1024*1024
MAX=4*1024**3
SETS={
    "sql":("mariadb.sql","zabbix.dump","maria-tables.tsv","pg-tables.tsv","source.tsv","head.txt"),
    "monitor":("head.txt","volumes.txt","containers.txt","alloy_data.tar.gz","alertmanager_data.tar.gz","grafana_data.tar.gz","prometheus_data.tar.gz","loki_data.tar.gz","mitre_audit_events.tar.gz","zabbix_snmptraps.tar.gz","zabbix_export.tar.gz"),
    "private":("bundle.cjenc","head.txt"),
}
def derive(password,salt):
    return Scrypt(salt=salt,length=32,n=2**17,r=8,p=1).derive(password)
def digest(stream,sink=None):
    h=hashlib.sha256()
    while True:
        data=stream.read(CHUNK)
        if not data: return h.hexdigest()
        h.update(data)
        if sink is not None: sink.write(data)
def expected_manifest(group,hashes):
    return "".join(hashes[f"{group}/{name}"]+"  "+name+"\n" for name in SETS[group]).encode()
def paths():
    for group,files in SETS.items():
        for name in (*files,"SHA256SUMS"):
            yield group,name

def regular(path):
    import stat
    if path.is_symlink() or not path.is_file():
        raise ValueError("invalid source")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    f=os.fdopen(fd,"rb")
    info=os.fstat(f.fileno())
    if not stat.S_ISREG(info.st_mode) or not 0<info.st_size<=MAX:
        f.close()
        raise ValueError("invalid source size")
    return f,info.st_size
def inspect_sources():
    hashes={}
    for group,files in SETS.items():
        for name in files:
            f,_=regular(Path("/source")/group/name)
            with f: hashes[f"{group}/{name}"]=digest(f)
        f,_=regular(Path("/source")/group/"SHA256SUMS")
        with f:
            if f.read(65537)!=expected_manifest(group,hashes):
                raise ValueError("source manifest mismatch")
    return hashes

class Writer:
    def __init__(self,ctx,out):
        self.ctx=ctx; self.out=out; self.n=0
    def write(self,data):
        self.n+=len(data)
        if self.n>MAX: raise ValueError("capsule too large")
        self.out.write(self.ctx.update(data))
        return len(data)
    def flush(self): self.out.flush()

class Reader:
    def __init__(self,ctx,stream,remaining):
        self.ctx=ctx; self.stream=stream; self.remaining=remaining
    def read(self,n):
        if n<0 or n>16*CHUNK: raise ValueError("read bound")
        n=min(n,self.remaining)
        data=self.stream.read(n)
        if len(data)!=n: raise ValueError("truncated capsule")
        self.remaining-=n
        return self.ctx.update(data)
    def finish(self):
        while self.remaining: self.read(min(CHUNK,self.remaining))
        self.ctx.finalize()

def seal(password):
    hashes=inspect_sources()
    salt,nonce=os.urandom(16),os.urandom(12)
    header=MAGIC+salt+nonce
    ctx=Cipher(algorithms.AES(derive(password,salt)),modes.GCM(nonce)).encryptor()
    ctx.authenticate_additional_data(header)
    out=sys.stdout.buffer
    out.write(header)
    writer=Writer(ctx,out)
    with tarfile.open(fileobj=writer,mode="w|",format=tarfile.USTAR_FORMAT) as tar:
        for group,name in paths():
            f,size=regular(Path("/source")/group/name)
            info=tarfile.TarInfo(group+"/"+name)
            info.size=size; info.mode=0o600
            with f: tar.addfile(info,f)
    out.write(ctx.finalize()); out.write(ctx.tag); out.flush()
    print("PASS: encrypted recovery capsule written; verify independently before accepting",file=sys.stderr)

def verify(password,target=None):
    if target is not None:
        if not target.is_dir() or any(target.iterdir()): raise ValueError('target must be empty')
        for group in SETS: (target/group).mkdir(mode=0o700)
    with Path("/capsule").open("rb") as f:
        length=os.fstat(f.fileno()).st_size
        header=f.read(len(MAGIC)+28)
        if not header.startswith(MAGIC) or not len(header)+16<length<=MAX+len(header)+16:
            raise ValueError("invalid capsule")
        salt=header[len(MAGIC):len(MAGIC)+16]; nonce=header[-12:]
        f.seek(-16,2); tag=f.read(16); f.seek(len(header))
        ctx=Cipher(algorithms.AES(derive(password,salt)),modes.GCM(nonce,tag)).decryptor()
        ctx.authenticate_additional_data(header)
        reader=Reader(ctx,f,length-len(header)-16)
        expected={g+"/"+n for g,n in paths()}
        hashes={}; manifests={}
        seen=set()
        with tarfile.open(fileobj=reader,mode="r|") as tar:
            for member in tar:
                if not member.isfile() or member.name not in expected or member.name in seen or not 0<member.size<=MAX:
                    raise ValueError("unexpected archive member")
                seen.add(member.name)
                stream=tar.extractfile(member)
                if member.name.endswith("/SHA256SUMS"):
                    raw=stream.read(65537)
                    if len(raw)!=member.size or len(raw)>65536: raise ValueError("manifest size")
                    manifests[member.name.split("/")[0]]=raw
                    if target is not None:
                        fd=os.open(target/member.name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
                        with os.fdopen(fd,"wb") as out: out.write(raw)
                elif target is None:
                    hashes[member.name]=digest(stream)
                else:
                    fd=os.open(target/member.name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
                    with os.fdopen(fd,"wb") as out: hashes[member.name]=digest(stream,out)
        reader.finish()
        if seen!=expected or set(manifests)!=set(SETS):
            raise ValueError("incomplete capsule")
        for group in SETS:
            if manifests[group]!=expected_manifest(group,hashes):
                raise ValueError("capsule manifest mismatch")
    print("PASS: authenticated encrypted capsule; three backup manifests and all",len(seen),"files verified")
if __name__=="__main__":
    try:
        pw=sys.stdin.buffer.readline(4097).rstrip(b"\n")
        if not 16<=len(pw)<=4096: raise ValueError("passphrase length")
        if sys.argv[1]=="seal": seal(pw)
        elif sys.argv[1]=="verify": verify(pw)
        elif sys.argv[1]=="unpack":
            # First authenticate without writing; repeat authentication on extraction.
            verify(pw)
            verify(pw,Path("/target"))
            print("PASS: backup sets reconstructed in private staging; no active volumes touched")
        else: raise ValueError("mode")
    except Exception as exc:
        print("FAIL recovery capsule:",type(exc).__name__,file=sys.stderr)
        sys.exit(1)

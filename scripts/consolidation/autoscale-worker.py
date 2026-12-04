"""Persistent dry-run worker. A trusted Docker CLI feeder supplies current minimal facts.
No socket, no subprocess, no credentials, no scaling; stale input never renews metrics."""
import json
from pathlib import Path
import sys
import time
import advisor

def main():
    project=sys.argv[1]
    path=Path("/input/inventory.json")
    previous=0
    last_notice=None
    def notice(reason):
        nonlocal last_notice
        if reason!=last_notice:
            print('REVIEW worker:',reason,flush=True)
            last_notice=reason
    while True:
        try:
            if path.is_symlink() or not path.is_file():
                notice("INPUT_MISSING")
                time.sleep(5)
                continue
            with path.open("rb") as f:
                raw=f.read(32769)
            if len(raw)>32768: raise ValueError("oversized input")
            data=json.loads(raw)
            stamp=data["captured_at"]
            if data["config"]["project"]!=project:
                notice("PROJECT_MISMATCH")
                time.sleep(5)
                continue
            if not 0<=time.time()-stamp<=30:
                notice("INPUT_STALE; last snapshot not renewed")
                time.sleep(5)
                continue
            if stamp>previous:
                last_notice=None
                previous=stamp
                rc=advisor.evaluate(data,publish=True)
                print("WORKER: capture",stamp,"result",rc,flush=True)
        except Exception as exc:
            notice(type(exc).__name__)
        time.sleep(5)
if __name__=="__main__":
    main()

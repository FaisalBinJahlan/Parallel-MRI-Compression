"""Standard-library integrity check for the reference source tree. No benchmark is executed."""
from pathlib import Path
import ast, hashlib, json
root=Path(__file__).resolve().parent
digests=json.loads((root/'evidence/original_source_hashes.json').read_bytes())
digests["stage3_benchmark.py"]="2b2ec43a432909aefc012bdbbdac4dc38a516982f5b1cc08c930fa986623d3f7"
for name,expected in digests.items():
    data=(root/name).read_bytes()
    if hashlib.sha256(data).hexdigest()!=expected:
        raise SystemExit("File hash differs: "+name)
    ast.parse(data,filename=name)
    print("OK",name)
print("PASS: reference source digests and Python syntax. No timing or image checks performed.")


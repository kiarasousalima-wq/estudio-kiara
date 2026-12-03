"""Check optional voice dependencies against a private isolated runtime copy."""
from pathlib import Path
from hashlib import sha256
import shutil, sys

assert len(sys.argv)==3
runtime=Path(sys.argv[1]).resolve()
staged=Path(sys.argv[2]).resolve()
dest=runtime/"Lib/site-packages"
assert (runtime/"python.exe").is_file() and dest.is_dir() and staged.is_dir()
def digest(path):return sha256(path.read_bytes()).hexdigest()
original={str(p.relative_to(runtime)):digest(p) for p in runtime.rglob("*") if p.is_file()}
plan=[]
for p in staged.rglob("*"):
    if not p.is_file() or "__pycache__" in p.parts or p.suffix==".pyc":continue
    target=dest/p.relative_to(staged)
    if target.exists():
        if not target.is_file() or digest(p)!=digest(target):
            raise RuntimeError("Optional package conflicts with core runtime: "+str(target.relative_to(runtime)))
    else:
        plan.append((p,target))
for p,target in plan:
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(p,target)
assert all(digest(runtime/name)==h for name,h in original.items())
print("CORE PRESERVED",len(original),"ADDITIONS",len(plan),flush=True)

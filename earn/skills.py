"""Pinned skill registry. Skills are instruction text only: nothing from them is ever executed.
  python skills.py verify
  python skills.py install NAME OWNER/REPO COMMIT PATH LICENSE_PATH AGENT[,AGENT]"""
import hashlib, json, re, sys, urllib.request
from pathlib import Path

DIR = Path(__file__).parent / "skills"
REGISTRY = DIR / "registry.json"
UNSAFE = re.compile(r"(curl|wget)[^\n|]*\|\s*(ba)?sh\b|rm -rf [/~]|ignore (all |any )?(previous|prior) instructions|"
                    r"(send|post|upload|exfiltrate)[^\n.]{0,40}(api[_ ]?key|secret|token|private key|seed phrase)", re.I)

def registry():
    return json.loads(REGISTRY.read_text())

def problems(rows=None, read=lambda r: (DIR / (r["name"] + ".md")).read_text()):
    found, names, hashes = [], set(), set()
    for r in rows if rows is not None else registry():
        try:
            text = read(r)
        except OSError:
            found.append(f"{r['name']}: file missing"); continue
        digest = hashlib.sha256(text.encode()).hexdigest()
        if digest != r["sha256"]:
            found.append(f"{r['name']}: content does not match pinned hash")
        if r["name"] in names or digest in hashes:
            found.append(f"{r['name']}: duplicate")
        if not re.fullmatch(r"[0-9a-f]{40}", r["commit"]) or not r.get("license"):
            found.append(f"{r['name']}: needs a full commit and a license")
        if UNSAFE.search(text):
            found.append(f"{r['name']}: unsafe instruction pattern")
        names.add(r["name"]); hashes.add(digest)
    return found

def load(agent, limit=3500):
    """Verified skill text for one specialist, loaded only when it runs."""
    out, names = [], []
    for r in registry():
        if agent in r["agents"] and not problems([r]):
            out.append((DIR / (r["name"] + ".md")).read_text()[:limit]); names.append(r["name"])
    return "\n\n".join(out), names

def install(name, repo, commit, path, license_path, agents):
    if not (re.fullmatch(r"[a-z0-9-]+", name) and re.fullmatch(r"[\w.-]+/[\w.-]+", repo)
            and re.fullmatch(r"[0-9a-f]{40}", commit)):
        raise ValueError("bad name, repo or commit")
    def get(p):
        with urllib.request.urlopen(f"https://raw.githubusercontent.com/{repo}/{commit}/{p}", timeout=30) as r:
            return r.read(200_000).decode()
    text, lic = get(path), get(license_path)
    row = {"name": name, "repo": repo, "commit": commit, "path": path, "license": lic.strip().splitlines()[0].strip(),
           "licenseFile": f"licenses/{name}.LICENSE", "sha256": hashlib.sha256(text.encode()).hexdigest(),
           "agents": agents.split(",")}
    rows = [r for r in registry() if r["name"] != name]  # same name = update
    bad = problems(rows + [row], lambda r: text if r["name"] == name else (DIR / (r["name"] + ".md")).read_text())
    if bad:
        raise ValueError("; ".join(bad))
    (DIR / f"{name}.md").write_text(text)
    (DIR / "licenses" / f"{name}.LICENSE").write_text(lic)
    REGISTRY.write_text(json.dumps(rows + [row], indent=2))

if __name__ == "__main__":
    if sys.argv[1:2] == ["install"]:
        install(*sys.argv[2:8])
    bad = problems()
    print("\n".join(bad) or f"{len(registry())} skills verified")
    sys.exit(bool(bad))

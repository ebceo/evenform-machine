"""Pass a finished reel from the Claude session to GitHub Actions, encrypted.

Claude sessions can't write to GitHub releases, and this repo is public. So the session encrypts the
video for handoff.crt and pushes it to a temporary branch. The tick workflow, the only holder of the
private key (secret HANDOFF_KEY), decrypts it, stores it on the draft release and deletes the branch.
"""
import hashlib
import os
import subprocess
import tempfile

from common import ROOT, clean, env, upload_asset

CERT = ROOT / "handoff.crt"


def _run(*args, **kw):
    r = subprocess.run(args, cwd=ROOT, capture_output=True, **kw)
    if r.returncode:
        raise RuntimeError(f"{args[0]} {args[1]} failed: {clean(r.stderr.decode(errors='replace'))}")
    return r.stdout


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def encrypt(src, dst):
    _run("openssl", "cms", "-encrypt", "-binary", "-aes-256-cbc", "-outform", "DER", "-in", src, "-out", dst, str(CERT))


def decrypt(src, dst):
    with tempfile.NamedTemporaryFile("w") as key:  # created readable by this user only
        key.write(env("HANDOFF_KEY") + "\n")
        key.flush()
        _run("openssl", "cms", "-decrypt", "-binary", "-inform", "DER", "-in", src, "-inkey", key.name, "-out", dst)


def send(path, asset):
    """Claude side. Returns the branch that holds the encrypted video."""
    branch = "handoff/" + asset.removesuffix(".mp4")
    with tempfile.TemporaryDirectory() as d:
        encrypt(path, f"{d}/reel.enc")
        blob = _run("git", "hash-object", "-w", f"{d}/reel.enc").decode().strip()
    tree = _run("git", "mktree", input=f"100644 blob {blob}\treel.enc\n".encode()).decode().strip()
    commit = _run("git", "commit-tree", tree, "-m", "encrypted reel, temporary").decode().strip()
    _run("git", "push", "--force", "origin", f"{commit}:refs/heads/{branch}")
    return branch


def store(sub):
    """GitHub side: decrypt, check, store on the draft release, delete the branch."""
    if not sub["handoff"].startswith("handoff/"):
        raise RuntimeError("unexpected handoff branch")
    ref = "refs/heads/" + sub["handoff"]
    with tempfile.TemporaryDirectory() as d:
        _run("git", "fetch", "--depth=1", "origin", ref)
        with open(f"{d}/reel.enc", "wb") as f:
            f.write(_run("git", "cat-file", "blob", "FETCH_HEAD:reel.enc"))
        decrypt(f"{d}/reel.enc", f"{d}/reel.mp4")
        if sha256(f"{d}/reel.mp4") != sub["sha256"]:
            raise RuntimeError("the video changed on the way")
        upload_asset(f"{d}/reel.mp4", sub["asset"])
    try:
        _run("git", "push", "origin", "--delete", ref)
    except RuntimeError as e:
        print(f"temporary branch not deleted: {e}")

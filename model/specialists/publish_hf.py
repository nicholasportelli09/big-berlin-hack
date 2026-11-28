"""Publish the five final adapters to Hugging Face and point SummitCore's model config at them.

Needs a Hugging Face login with write access to the target namespace on this Mac (`hf auth login`, done by Wiktor;
the token is never printed or committed). Staged files: ~/summit-assets/hf-staging/summit-adapters (gguf/<role>.gguf,
mlx/<role>/adapter_config.json + adapter_model.safetensors, README.md, LICENSE files).
Run: ~/summit-assets/tools/venv/bin/python model/specialists/publish_hf.py <namespace/repo> [--private]
Then it fills `source` (repo, revision, path/size/sha256 per file, from /api/models/<repo>?blobs=true) of the ten
adapter artifacts in ios/SummitCore/Config/summit-models.json OF THE CHECKOUT IT RUNS FROM (merge origin/main into it
first so the config is current) and changes nothing else.
"""
import json
import sys
from pathlib import Path

from huggingface_hub import HfApi

STAGE = Path.home() / "summit-assets/hf-staging/summit-adapters"
CONFIG = Path(__file__).resolve().parents[2] / "ios/SummitCore/Config/summit-models.json"
ROLES = ["router", "controller", "emergency", "knowledge", "vision"]


def main() -> int:
    repo = sys.argv[1]
    api = HfApi()
    who = api.whoami()
    print("logged in as", who.get("name"))
    api.create_repo(repo, repo_type="model", private="--private" in sys.argv, exist_ok=True)
    commit = api.upload_folder(folder_path=str(STAGE), repo_id=repo, repo_type="model",
                               commit_message="SUMMIT adapters: router-it3, controller-it2, emergency-it1, knowledge-it1, vision-it1")
    info = api.model_info(repo, files_metadata=True)
    revision = info.sha
    blobs = {s.rfilename: s for s in info.siblings}

    def entry(path: str) -> dict:
        b = blobs[path]
        sha = b.lfs.sha256 if b.lfs else None
        if sha is None:  # small non-LFS file: hash the staged copy
            import hashlib
            sha = hashlib.sha256((STAGE / path).read_bytes()).hexdigest()
        return {"path": path, "size": b.size, "sha256": sha}

    text = CONFIG.read_text()
    sources = {}
    for role in ROLES:
        sources[f"{role}-adapter-gguf"] = {"repo": repo, "revision": revision, "files": [entry(f"gguf/{role}.gguf")]}
        sources[f"{role}-adapter-mlx"] = {"repo": repo, "revision": revision, "files": [
            entry(f"mlx/{role}/adapter_config.json"), entry(f"mlx/{role}/adapter_model.safetensors")]}
    # Replace only each adapter's `"source": null`, in the file's own style (1-space indent), so nothing else changes.
    for key, source in sources.items():
        start = text.index(f'"{key}": {{')
        pos = text.index('"source": null', start)
        lead = text[text.rfind("\n", 0, pos) + 1:pos]
        block = json.dumps(source, indent=1, ensure_ascii=False).replace("\n", "\n" + lead)
        text = text[:pos] + '"source": ' + block + text[pos + len('"source": null'):]
    check = json.loads(text)
    assert all(check["artifacts"][k]["source"] == v for k, v in sources.items())
    CONFIG.write_text(text)
    print(f"https://huggingface.co/{repo}  revision {revision}  ({getattr(commit, 'oid', '')})")
    print(f"updated {CONFIG}: 10 adapter sources")
    return 0


if __name__ == "__main__":
    sys.exit(main())

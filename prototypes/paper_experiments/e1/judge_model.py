"""E1: MT-Bench's judge as a text-only model (DECISIONS DEC-132).

vLLM 0.19.1 cannot load Mistral-Small-3.2-24B with its image encoder against transformers 5.21 (an import of
`PixtralRotaryEmbedding`, since renamed). The judge needs no images, and the language part is a plain Mistral
decoder: this writes a folder with the pinned revision's `params.json` without `vision_encoder`, its
tokenizer, and its weights, so vLLM loads `MistralForCausalLM`.

  python judge_model.py            link the weights file (vLLM skips the image tensors if it can)
  python judge_model.py --copy     write the weights without the image tensors (about 47 GB)

Run with the `bft-mas-llm` environment's Python (`safetensors`, for --copy).
"""
import json
import os
import sys
from pathlib import Path

REPO = "mistralai/Mistral-Small-3.2-24B-Instruct-2506"
REVISION = "95a6d26c4bfb886c58daf9d3f7332c857cb27b43"
OUT = Path.home() / ".cache" / "bft-mas-e1" / "mistral-small-3.2-24b-text"
IMAGE_PREFIXES = ("vision_encoder.", "vision_language_adapter.", "patch_merger.", "pre_mm_projector_norm.")


def main():
    # only the files the judge needs were downloaded (the mistral format), so read the snapshot folder directly
    hub = Path(os.environ.get("HF_HUB_CACHE", Path.home() / ".cache" / "huggingface" / "hub"))
    src = hub / f"models--{REPO.replace('/', '--')}" / "snapshots" / REVISION
    OUT.mkdir(parents=True, exist_ok=True)
    params = json.loads((src / "params.json").read_text())
    params.pop("vision_encoder", None)
    (OUT / "params.json").write_text(json.dumps(params, indent=1))
    for name in ("tekken.json", "SYSTEM_PROMPT.txt", "generation_config.json"):
        target = OUT / name
        if target.is_symlink() or target.exists():
            target.unlink()
        target.symlink_to((src / name).resolve())
    weights = OUT / "consolidated.safetensors"
    if weights.is_symlink() or weights.exists():
        weights.unlink()
    if "--copy" in sys.argv[1:]:
        from safetensors import safe_open
        from safetensors.torch import save_file
        with safe_open(str(src / "consolidated.safetensors"), "pt") as fh:
            tensors = {k: fh.get_tensor(k) for k in fh.keys() if not k.startswith(IMAGE_PREFIXES)}
            meta = fh.metadata()
        save_file(tensors, str(weights), metadata=meta)
        print(f"wrote {len(tensors)} text tensors to {weights}")
    else:
        weights.symlink_to((src / "consolidated.safetensors").resolve())
        print(f"linked {weights}")
    print(OUT)


if __name__ == "__main__":
    main()

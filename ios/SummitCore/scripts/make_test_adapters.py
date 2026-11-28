"""Make LoRA test adapters for the two engines, without PyTorch, so adapter loading and switching can be tested
before Aristé's trained adapters exist. Each run writes two adapters on the full-attention q_proj / v_proj layers:

  zero  B = 0, so the output must be exactly the base model's (proves loading changes nothing it should not)
  loud  large random A and B, so the output must differ from the base (proves the adapter is really applied)

  python make_test_adapters.py gguf <base.gguf> <out-dir>      -> <out-dir>/{zero,loud}.gguf      (llama.cpp)
  python make_test_adapters.py mlx  <mlx-model-dir> <out-dir>  -> <out-dir>/{zero,loud}/           (MLX, PEFT format)

The gguf mode needs numpy and llama.cpp's gguf-py (PYTHONPATH=~/summit-assets/tools/llama.cpp-src/gguf-py).
The mlx mode is plain Python. MLX adapters use Hugging Face PEFT key names for Qwen3.5
(base_model.model.model.language_model.layers.N...), the format distil labs exports, so the MLX engine's path
remapping is exercised too.
"""

import json
import random
import struct
import sys
from pathlib import Path

RANK, ALPHA = 8, 16
TARGETS = ("q", "v")


def gguf_mode(base: Path, out: Path):
    import numpy as np
    from gguf import GGUFReader, GGUFWriter, GGUFType, Keys

    reader = GGUFReader(str(base))
    arch = bytes(reader.fields["general.architecture"].parts[-1]).decode()
    targets = [t for t in reader.tensors if any(t.name.endswith(f".attn_{x}.weight") for x in TARGETS)]
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(0)
    for name, loud in (("zero", False), ("loud", True)):
        w = GGUFWriter(str(out / f"{name}.gguf"), arch)
        w.add_type(GGUFType.ADAPTER)
        w.add_string(Keys.Adapter.TYPE, "lora")
        w.add_float32(Keys.Adapter.LORA_ALPHA, float(ALPHA))
        for t in targets:
            n_in, n_out = int(t.shape[0]), int(t.shape[1])  # ggml order: ne0 = input features
            a = (rng.standard_normal((RANK, n_in)) * (0.5 if loud else 0.01)).astype(np.float32)
            b = (rng.standard_normal((n_out, RANK)) * 0.5).astype(np.float32) if loud \
                else np.zeros((n_out, RANK), np.float32)
            w.add_tensor(t.name + ".lora_a", a)
            w.add_tensor(t.name + ".lora_b", b)
        w.write_header_to_file()
        w.write_kv_data_to_file()
        w.write_tensors_to_file()
        w.close()
        print("wrote", out / f"{name}.gguf", f"({len(targets)} layers)")


def safetensors_header(path: Path) -> dict:
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        return json.loads(f.read(n))


def write_safetensors(path: Path, tensors: dict):
    header, blobs, offset = {}, [], 0
    for name, (shape, values) in tensors.items():
        data = struct.pack(f"<{len(values)}f", *values)
        header[name] = {"dtype": "F32", "shape": shape, "data_offsets": [offset, offset + len(data)]}
        blobs.append(data)
        offset += len(data)
    raw = json.dumps(header).encode()
    raw += b" " * ((8 - len(raw) % 8) % 8)
    with open(path, "wb") as f:
        f.write(struct.pack("<Q", len(raw)))
        f.write(raw)
        for b in blobs:
            f.write(b)


def mlx_mode(model_dir: Path, out: Path):
    config = json.loads((model_dir / "config.json").read_text())
    group = (config.get("quantization") or {}).get("group_size", 64)
    header = {}
    for f in sorted(model_dir.glob("*.safetensors")):
        header.update(safetensors_header(f))
    layers = []
    for key, meta in header.items():
        for x in TARGETS:
            suffix = f".self_attn.{x}_proj.weight"
            if key.startswith("language_model.model.layers.") and key.endswith(suffix):
                module = key[: -len(".weight")]
                scales = header.get(module + ".scales")
                n_out = meta["shape"][0]
                n_in = scales["shape"][1] * group if scales else meta["shape"][1]
                layer = module.split(".layers.")[1]  # "3.self_attn.q_proj"
                layers.append((layer, n_in, n_out))
    rng = random.Random(0)
    for name, loud in (("zero", False), ("loud", True)):
        d = out / name
        d.mkdir(parents=True, exist_ok=True)
        tensors = {}
        for layer, n_in, n_out in layers:
            peft = f"base_model.model.model.language_model.layers.{layer}"
            tensors[peft + ".lora_A.weight"] = ([RANK, n_in], [rng.gauss(0, 0.5 if loud else 0.01)
                                                              for _ in range(RANK * n_in)])
            tensors[peft + ".lora_B.weight"] = ([n_out, RANK], [rng.gauss(0, 0.5) if loud else 0.0
                                                               for _ in range(n_out * RANK)])
        write_safetensors(d / "adapter_model.safetensors", tensors)
        (d / "adapter_config.json").write_text(json.dumps({
            "peft_type": "LORA", "r": RANK, "lora_alpha": ALPHA, "lora_dropout": 0.0,
            "target_modules": [f"{x}_proj" for x in TARGETS], "task_type": "CAUSAL_LM"}, indent=1))
        print("wrote", d, f"({len(layers)} modules)")


if __name__ == "__main__":
    mode, src, dst = sys.argv[1], Path(sys.argv[2]).expanduser(), Path(sys.argv[3]).expanduser()
    {"gguf": gguf_mode, "mlx": mlx_mode}[mode](src, dst)

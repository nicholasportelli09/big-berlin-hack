"""Lift on the MLX runtime: base vs fine-tuned specialists with mlx-lm (same scoring as eval_llama.py).

Criterion 1 on MLX: mlx-community/Qwen3.5-2B-4bit + the five final distil PEFT adapters, loaded the way the app's
PEFTRemap.swift does it (each PEFT module matched to the one MLX module ending in the same `layers.N.<rest>`;
lora_a = A^T, lora_b = B^T, scale = alpha / r). One base in memory; the adapter weights are swapped per request
(all-zero lora_b = the plain base). Temperature 0, thinking off, each model's exact trained prompt and tools.
Run with the venv that has mlx-lm:
  ~/summit-assets/tools/venv/bin/python model/specialists/eval_mlx.py router --label mlx-base           # base
  ~/summit-assets/tools/venv/bin/python model/specialists/eval_mlx.py router --label mlx-tuned --lora 0
  ~/summit-assets/tools/venv/bin/python model/specialists/eval_mlx.py e2e --label mlx-tuned-all \
      --lora-map router=0,controller=1,emergency=2,knowledge=3
Adapter ids: 0 router-it3, 1 controller-it2, 2 emergency-it1, 3 knowledge-it1, 4 vision-it1. Appends to
model/specialists/results.jsonl (model, label, exact_match, per group, latency, tokens/s).
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import mlx.core as mx
from mlx.utils import tree_flatten
from mlx_lm import load
from mlx_lm.generate import stream_generate
from mlx_lm.sample_utils import make_sampler
from mlx_lm.tuner.lora import LoRALinear

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_llama as E  # noqa: E402  (scoring, test sets, prompts, tool sets)

BASE = Path.home() / "summit-assets/models/mlx/Qwen3.5-2B-4bit"
ADAPTER_DIR = Path.home() / "summit-assets/models/adapters"
ADAPTERS = ["router-it3-2B", "controller-it2-2B", "emergency-it1-2B", "knowledge-it1-2B", "vision-it1-2B"]
RANK, SCALE = 64, 1.0

model, tok = load(str(BASE))
SAMPLER = make_sampler(temp=0.0)
TARGETS = ("self_attn.q_proj", "self_attn.k_proj", "self_attn.v_proj", "self_attn.o_proj",
           "mlp.gate_proj", "mlp.up_proj", "mlp.down_proj")


def attach_lora() -> dict[str, LoRALinear]:
    """Wrap every target linear of every layer in a LoRALinear (rank 64, scale 1.0, lora_b = 0)."""
    wrapped = {}
    for i, layer in enumerate(model.language_model.model.layers):
        for rel in TARGETS:
            parent_name, leaf = rel.split(".")
            parent = getattr(layer, parent_name, None)
            if parent is None or not hasattr(parent, leaf):
                continue  # linear-attention layers have no self_attn
            lora = LoRALinear.from_base(getattr(parent, leaf), r=RANK, scale=SCALE, dropout=0.0)
            setattr(parent, leaf, lora)
            wrapped[f"layers.{i}.{rel}"] = lora
    return wrapped


WRAPPED = attach_lora()


def load_peft(folder: Path) -> dict[str, tuple[mx.array, mx.array]]:
    cfg = json.loads((folder / "adapter_config.json").read_text())
    assert cfg.get("r") == RANK and float(cfg.get("lora_alpha")) / cfg["r"] == SCALE, cfg
    raw = mx.load(str(folder / "adapter_model.safetensors"))
    out: dict[str, list] = {}
    for key, t in raw.items():
        m = re.search(r"(layers\.\d+\..+)\.lora_([AB])\.weight$", key)
        assert m, key
        slot = out.setdefault(m.group(1), [None, None])
        slot[0 if m.group(2) == "A" else 1] = t.T  # PEFT A [r, in] -> lora_a [in, r]; B [out, r] -> lora_b [r, out]
    missing = set(out) - set(WRAPPED)
    assert not missing, f"adapter modules with no MLX target: {sorted(missing)[:5]}"
    return {k: (a, b) for k, (a, b) in out.items()}


ADAPTER_WEIGHTS = [load_peft(ADAPTER_DIR / name / "model-adapter") for name in ADAPTERS]
_current: list = [-2]


def use_adapter(idx: int | None) -> None:
    key = -1 if idx is None else idx
    if _current[0] == key:
        return
    for name, lora in WRAPPED.items():
        if idx is not None and name in ADAPTER_WEIGHTS[idx]:
            a, b = ADAPTER_WEIGHTS[idx][name]
            lora.lora_a, lora.lora_b = a.astype(lora.lora_a.dtype), b.astype(lora.lora_b.dtype)
        else:
            lora.lora_b = mx.zeros_like(lora.lora_b)
    mx.eval(model.parameters())
    _current[0] = key


def coerce(value: str, schema: dict):
    v = value.strip()
    kind = schema.get("type")
    try:
        if kind == "integer":
            return int(v)
        if kind == "number":
            return float(v)
        if kind == "boolean":
            return {"true": True, "false": False}.get(v.lower(), v)
        if kind in ("array", "object"):
            return json.loads(v)
    except (ValueError, json.JSONDecodeError):
        return v
    return v


def parse_calls(text: str, tools: list) -> list[dict]:
    schemas = {t["function"]["name"]: t["function"]["parameters"].get("properties", {}) for t in tools}
    calls = []
    for block in re.findall(r"<tool_call>(.*?)</tool_call>", text, re.S):
        fm = re.search(r"<function=([^>\s]+)>(.*?)</function>", block, re.S)
        if fm:
            name, body = fm.group(1).strip(), fm.group(2)
            args = {k.strip(): coerce(v, schemas.get(name, {}).get(k.strip(), {}))
                    for k, v in re.findall(r"<parameter=([^>]+)>(.*?)</parameter>", body, re.S)}
            calls.append({"name": name, "arguments": args})
        else:  # JSON style
            try:
                j = json.loads(block.strip())
                calls.append({"name": j["name"], "arguments": j.get("arguments") or {}})
            except (json.JSONDecodeError, KeyError):
                calls.append({"name": "__unparsed__", "arguments": {"raw": block.strip()[:80]}})
    return calls


def run_model(name: str, user: str, port: str, lora: int | None):
    use_adapter(lora)
    tools = None if name == "router" else E.TOOLSETS[name]
    msgs = [{"role": "system", "content": E.TASKS[name]}, {"role": "user", "content": user}]
    prompt = tok.apply_chat_template(msgs, tools=tools, tokenize=False, add_generation_prompt=True,
                                     enable_thinking=False)
    t0, text, last = time.perf_counter(), "", None
    for resp in stream_generate(model, tok, prompt, max_tokens=8 if name == "router" else 256, sampler=SAMPLER):
        text += resp.text
        last = resp
    secs = time.perf_counter() - t0
    timings = {"predicted_per_second": getattr(last, "generation_tps", 0), "prompt_per_second": getattr(last, "prompt_tps", 0)}
    if name == "router":
        return text.strip(), timings, secs
    calls = E.norm(parse_calls(text, tools))
    if calls:
        return calls, timings, secs
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip(), timings, secs


E.run_model = run_model  # eval_model / eval_e2e in eval_llama now run on MLX

if __name__ == "__main__":
    E.main()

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
from mlx_lm.models.cache import make_prompt_cache
from mlx_lm.tuner.lora import LoRALinear

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_llama as E  # noqa: E402  (scoring, test sets, prompts, tool sets)

import os
BASE = Path(os.environ.get("MLX_BASE", str(Path.home() / "summit-assets/models/mlx/Qwen3.5-2B-4bit-text")))
USE_PREFIX_CACHE = os.environ.get("MLX_PREFIX_CACHE", "1") == "1"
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


def prompt_tokens(name: str, user: str) -> list[int]:
    tools = None if name == "router" else E.TOOLSETS[name]
    msgs = [{"role": "system", "content": E.TASKS[name]}, {"role": "user", "content": user}]
    out = tok.apply_chat_template(msgs, tools=tools, tokenize=True, add_generation_prompt=True, enable_thinking=False)
    return list(out["input_ids"] if isinstance(out, dict) else out)


_PREFIX: dict = {}


def prefix_cache(name: str, idx):
    """KV state of the part of the prompt shared by every request of this model (system prompt + tools), computed
    once per (model, adapter) and copied per request: the same idea as the app's per-role prompt snapshots."""
    key = (name, idx)
    if key not in _PREFIX:
        a, b = prompt_tokens(name, "aaaa bbbb"), prompt_tokens(name, "zzzz yyyy")
        n = next(i for i, (x, y) in enumerate(zip(a, b)) if x != y) - 2   # back off past any merge at the boundary
        cache = make_prompt_cache(model)
        model(mx.array(a[:n])[None], cache=cache)
        mx.eval([c.state for c in cache])
        _PREFIX[key] = (a[:n], cache)
    return _PREFIX[key]


def _deep(x):
    if isinstance(x, mx.array):
        return x + 0
    if isinstance(x, (list, tuple)):
        return type(x)(_deep(y) for y in x)
    return x


def clone(cache):
    """Deep copy. Sharing the arrays is NOT safe: Qwen3.5's linear-attention state (ArraysCache) is updated in place,
    so a shared snapshot is corrupted after its first use (measured: 15/24 identical outputs shared, 22/24 deep-copied;
    the 2 left are long free-text rambles of the untrained base, wrong either way)."""
    new = make_prompt_cache(model)
    for dst, src in zip(new, cache):
        dst.state = _deep(src.state)
    return new


def run_model(name: str, user: str, port: str, lora: int | None):
    use_adapter(lora)
    tools = None if name == "router" else E.TOOLSETS[name]
    full = prompt_tokens(name, user)
    prompt, cache = full, None
    if USE_PREFIX_CACHE:
        pre, pc = prefix_cache(name, lora)
        if full[:len(pre)] == pre:
            prompt, cache = full[len(pre):], clone(pc)
    t0, text, last = time.perf_counter(), "", None
    for resp in stream_generate(model, tok, prompt, max_tokens=8 if name == "router" else 256, sampler=SAMPLER,
                                prompt_cache=cache):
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
_summary = E.summary


def summary_with_memory(*args, **kwargs):
    out = _summary(*args, **kwargs)
    out["runtime"] = f"mlx {BASE.name}"
    out["peak_memory_gb"] = round(mx.get_peak_memory() / 1e9, 2)
    return out


E.summary = summary_with_memory

if __name__ == "__main__":
    E.main()

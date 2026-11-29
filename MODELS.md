# The five fine-tuned adapters (open weights)

SUMMIT runs one base model, **Qwen3.5-2B** (Apache-2.0), on the phone and switches in a small LoRA adapter (rank 64)
for each task. The five adapters were trained with [distil labs](PARTNERS.md#1-distil-labs-the-five-models) and are public on
Hugging Face:

**https://huggingface.co/riripatate/summit-adapters**

The weight files are not in this git repository; download them as shown below.

## What each adapter does

| Adapter | Iteration | Its one job | Untrained → fine-tuned (exact match) |
|---|---|---|---|
| `router` | 3 | picks which specialist (or specialists) handles a spoken request | 0.654 → 0.976 |
| `controller` | 3 | map actions as tool calls: fly to, layers, views, known routes, new walking routes (also through or away from a named place) | 0.670 → 0.968 |
| `emergency` | 1 | a structured rescue report with only the facts the user stated | 0.348 → 0.826 |
| `knowledge` | 1 | picks the stored answer: avalanche bulletin, terrain, hazards, first aid, gear, position, alpine terms | 0.589 → 0.906 |
| `vision` | 1 | turns a photo description into a possible hazard, a level and an action | 0.282 → 0.867 |

End to end (sentence → router → specialist → app actions): 0.418 → 0.901 on 292 held-out requests. How these were
measured: [README, Results](README.md#results-fine-tuned-against-the-same-model-untrained).

Each adapter expects the exact system prompt and tool list it was trained with: [`shared/prompts/`](shared/prompts) and
[`shared/specialists.json`](shared/specialists.json). With another prompt the accuracy drops.

## Files the app uses (llama.cpp, GGUF F16)

Pinned in [`ios/SummitCore/Config/summit-models.json`](ios/SummitCore/Config/summit-models.json); `summit-models download`
checks size and sha256.

| File | Revision | Size (bytes) | sha256 |
|---|---|---|---|
| [`gguf/router.gguf`](https://huggingface.co/riripatate/summit-adapters/blob/cd0ae98bb796e72f4ad3642b226eab57dfa02590/gguf/router.gguf) | `cd0ae98` | 87307264 | `6c5b614fc1fc142f137c2d40b8deedc9b3cedae432053f8984a5b69999922e4f` |
| [`gguf/controller.gguf`](https://huggingface.co/riripatate/summit-adapters/blob/468d9e2003083bd85d406de73364e26727125bff/gguf/controller.gguf) | `468d9e2` | 87307264 | `7dfdf0aff0dc7a24f025a68a8e819a8c26bcbeb0bd0666e46b1e9650af909a91` |
| [`gguf/emergency.gguf`](https://huggingface.co/riripatate/summit-adapters/blob/cd0ae98bb796e72f4ad3642b226eab57dfa02590/gguf/emergency.gguf) | `cd0ae98` | 87307264 | `e70b229a03900faab25ffbcaa04ee20b52945bbb56e2d6fac07b8309bc866414` |
| [`gguf/knowledge.gguf`](https://huggingface.co/riripatate/summit-adapters/blob/cd0ae98bb796e72f4ad3642b226eab57dfa02590/gguf/knowledge.gguf) | `cd0ae98` | 87307264 | `81ed365c3b3528be3d30e48fb85620ae0e1c69de7c7cdb6c54e830746016406c` |
| [`gguf/vision.gguf`](https://huggingface.co/riripatate/summit-adapters/blob/cd0ae98bb796e72f4ad3642b226eab57dfa02590/gguf/vision.gguf) | `cd0ae98` | 87307264 | `4dd14fc6296a33e5ddbbcb9144a121028748df0e67e55901ae9191f741e30748` |

Full revisions: `cd0ae98bb796e72f4ad3642b226eab57dfa02590`, `468d9e2003083bd85d406de73364e26727125bff`.

The same repository also has the adapters as trained, in Hugging Face PEFT format (`mlx/<adapter>/adapter_config.json` and
`adapter_model.safetensors`, 174616272 bytes each, also pinned with sha256 in the config). They are for MLX or
Transformers; the app does not ship them, and `mlx/controller/` is still iteration 2.

## Download

No Hugging Face account or token is needed. With the app's tool (sha256-checked, base models included):

```sh
cd ios/SummitCore
swift run summit-models download llama.cpp
swift run summit-models status
```

Or only the adapters, with the Hugging Face CLI:

```sh
hf download riripatate/summit-adapters --revision cd0ae98bb796e72f4ad3642b226eab57dfa02590 \
  gguf/router.gguf gguf/emergency.gguf gguf/knowledge.gguf gguf/vision.gguf --local-dir summit-adapters
hf download riripatate/summit-adapters --revision 468d9e2003083bd85d406de73364e26727125bff \
  gguf/controller.gguf --local-dir summit-adapters
```

With llama.cpp: `llama-server -m Qwen3.5-2B-Q4_K_M.gguf --lora summit-adapters/gguf/router.gguf` (the base is
[`unsloth/Qwen3.5-2B-GGUF`](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF), pinned in the same config).

## Licence

The weights are public, but they are not under an OSI open-source licence:

- **Adapters:** the distil labs R&D License (`LICENSE` in the Hugging Face repository). It allows reproducing,
  distributing and making them available to the public for **non-commercial prototyping and research & development**;
  derived models keep this licence. For commercial use, contact distil labs.
- **Base model:** Qwen3.5-2B, Apache-2.0 (`STUDENT_LICENSE`), which applies and must be passed on.
- **Teacher model** that generated the training data: GLM, MIT (`TEACHER_LICENSE`).

The code in this repository is under the [MIT licence](LICENSE); the adapters are not part of it.

## Limits

- Narrow by design: each adapter only knows the SUMMIT tool list, prompts and the Zermatt / Matterhorn area.
- About 1 request in 10 end to end gets a wrong or incomplete action. English only.
- Tested with the Qwen3.5-2B Q4_K_M base on llama.cpp.
- An aid for planning and reporting. The adapters do not judge whether terrain, snow or weather allow a tour, and they do
  not replace the official avalanche bulletin, a guide or a call to the rescue services.

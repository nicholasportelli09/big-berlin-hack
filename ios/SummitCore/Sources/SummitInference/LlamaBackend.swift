import Foundation
import SummitContract

/// llama.cpp on the device. **Agent 1 builds this** (backend task "llama.cpp" + "Model manager"):
///
/// - Add the llama.cpp xcframework as a binary target (`~/summit-assets/ios/llama-b12816-xcframework.zip`,
///   the same build as in `~/summit-assets/ios/spm-prefetch/Package.swift`; macOS slice for `swift test`).
/// - `loadBase`: `llama_model_load_from_file` with Metal (all layers on the GPU), one context, n_ctx about 4096
///   (the knowledge prompt is ~12k characters, about 3.5k tokens).
/// - `setAdapter`: `llama_adapter_lora_init` once per file (cache them), `llama_set_adapter_lora` /
///   `llama_clear_adapter_lora` per request. If Qwen3.5 LoRA does not load, fall back to one merged GGUF per role.
/// - `complete`: tokenize (parse special tokens), greedy sampling (temperature 0, as the eval), stop at
///   `<|im_end|>` or `request.stop`, honour `request.grammar` with the GBNF sampler. Reuse the KV cache prefix
///   between requests of the same role (the system prompt is long and fixed).
/// - Measure: load time, tokens per second, peak memory, on the Mac and later on the iPhone 16 Pro.
public final class LlamaBackend: InferenceBackend, @unchecked Sendable {
    public init() {}

    public func loadBase(at url: URL) async throws {
        throw InferenceError.notImplemented("LlamaBackend.loadBase")
    }

    public func setAdapter(at url: URL?) async throws {
        throw InferenceError.notImplemented("LlamaBackend.setAdapter")
    }

    public func complete(_ request: GenerationRequest) async throws -> String {
        throw InferenceError.notImplemented("LlamaBackend.complete")
    }

    public func unloadAll() async {}
}

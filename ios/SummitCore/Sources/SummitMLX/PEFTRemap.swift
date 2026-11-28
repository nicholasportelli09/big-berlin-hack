import Foundation
import MLX
import MLXLMCommon
import MLXNN

/// Loads a LoRA adapter directory for MLX in either format:
///
/// - **MLX-native** (`mlx_lm.lora` output): `adapter_config.json` with `fine_tune_type` + `adapters.safetensors`.
///   Handed to mlx-swift-lm's own loader.
/// - **Hugging Face PEFT** (what distil labs exports): `adapter_config.json` with `peft_type`/`r`/`lora_alpha` +
///   `adapter_model.safetensors`. mlx-swift-lm's PEFT loader keeps PEFT's module paths, but a PEFT adapter trained
///   on Hugging Face's Qwen3.5 names layers `model.language_model.layers.N...` while MLX's Qwen3.5 module is
///   `language_model.model.layers.N...`. So the paths are remapped here: each adapter module is matched to the one
///   model module that ends with the same `layers.N.<rest>`.
enum PEFTRemap {
    static func loadAdapter(at directory: URL, for model: any MLXLMCommon.LanguageModel) throws -> ModelAdapter {
        let configURL = directory.appending(path: "adapter_config.json")
        let config = try JSONValueLite.object(at: configURL)
        if config["fine_tune_type"] != nil {
            return try ModelAdapterFactory.shared.registry.createAdapter(
                directory: directory, adapterType: (config["fine_tune_type"] as? String) ?? "lora")
        }
        guard (config["peft_type"] as? String)?.uppercased() ?? "LORA" == "LORA" else {
            throw ModelAdapterError.unsupportedAdapterType("PEFT \(config["peft_type"] ?? "?")")
        }
        guard (config["use_dora"] as? Bool) != true else {
            throw ModelAdapterError.unsupportedAdapterType("PEFT LoRA with use_dora")
        }
        guard let rank = config["r"] as? Int, let alpha = (config["lora_alpha"] as? NSNumber)?.floatValue else {
            throw ModelAdapterError.unsupportedAdapterType("PEFT config without r / lora_alpha")
        }
        // Per-module ranks or alphas would need a scale per layer; refuse rather than apply the wrong one.
        for key in ["rank_pattern", "alpha_pattern"] {
            if let pattern = config[key] as? [String: Any], !pattern.isEmpty {
                throw ModelAdapterError.unsupportedAdapterType("PEFT \(key) is not supported")
            }
        }
        // rsLoRA scales by alpha / sqrt(r) instead of alpha / r.
        let scale = (config["use_rslora"] as? Bool) == true ? alpha / Float(rank).squareRoot() : alpha / Float(rank)
        let raw = try MLX.loadArrays(url: directory.appending(path: "adapter_model.safetensors"))
        let modulePaths = Set(model.parameters().flattened().map { key, _ in
            String(key.split(separator: ".").dropLast().joined(separator: "."))
        })
        var renamed: [String: MLXArray] = [:]
        var relativeKeys = Set<String>()
        for (key, tensor) in raw {
            let (path, param): (String, String)
            if key.hasSuffix(".lora_A.weight") {
                (path, param) = (String(key.dropLast(".lora_A.weight".count)), "lora_a")
            } else if key.hasSuffix(".lora_B.weight") {
                (path, param) = (String(key.dropLast(".lora_B.weight".count)), "lora_b")
            } else {
                // A full trained tensor (modules_to_save, embeddings) cannot be applied as LoRA: loading only the
                // LoRA part would run a different model than the one that was evaluated.
                throw ModelAdapterError.unsupportedLayer(key: key, type: "not a LoRA A/B tensor")
            }
            guard let layerPart = layerSuffix(path) else {
                throw ModelAdapterError.unsupportedLayer(key: key, type: "not inside a numbered layer")
            }
            let matches = modulePaths.filter { $0.hasSuffix("." + layerPart.full) || $0 == layerPart.full }
            guard matches.count == 1, let target = matches.first else {
                throw ModelAdapterError.unsupportedLayer(key: key, type: "\(matches.count) model modules match")
            }
            // PEFT: lora_A [r, in], lora_B [out, r]. MLX: lora_a [in, r], lora_b [r, out].
            renamed["\(target).\(param)"] = tensor.transposed()
            relativeKeys.insert(layerPart.relative)
        }
        guard !renamed.isEmpty else { throw ModelAdapterError.unsupportedAdapterType("no LoRA tensors") }
        let configuration = LoRAConfiguration(
            numLayers: 1024, fineTuneType: .lora,
            loraParameters: .init(rank: rank, scale: scale,
                                  dropout: 0, keys: relativeKeys.sorted()))
        return LoRAContainer(configuration: configuration, parameters: ModuleParameters.unflattened(renamed))
    }

    /// `x.y.layers.3.self_attn.q_proj` -> full `layers.3.self_attn.q_proj`, relative `self_attn.q_proj`.
    static func layerSuffix(_ path: String) -> (full: String, relative: String)? {
        let parts = path.split(separator: ".").map(String.init)
        guard let i = parts.indices.dropLast(2).first(where: { parts[$0] == "layers" && Int(parts[$0 + 1]) != nil })
        else { return nil }
        return (parts[i...].joined(separator: "."), parts[(i + 2)...].joined(separator: "."))
    }
}

/// Reads a small JSON object with Foundation (adapter configs).
enum JSONValueLite {
    static func object(at url: URL) throws -> [String: Any] {
        guard let object = try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [String: Any] else {
            throw ModelAdapterError.unsupportedAdapterType("adapter_config.json is not an object")
        }
        return object
    }
}

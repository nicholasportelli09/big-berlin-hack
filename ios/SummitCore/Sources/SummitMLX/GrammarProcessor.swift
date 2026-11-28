// PROTOTYPE (local branch, not for main): schema-constrained decoding for MLX. llama.cpp's engine decodes under
// the GBNF grammar from `GrammarBuilder` (tool names and enum values from shared/tools.json); MLX only checked
// after. This runs the same grammar through llama.cpp's grammar sampler on MLX's token ids, as a LogitProcessor.
// Qwen3.5's MLX tokenizer and llama.cpp's Qwen3.5 vocabulary (a 6 MB vocab-only GGUF) use the same ids.
import Foundation
import MLX
import MLXLMCommon
import SummitInference
import llama

/// The tokenizer side of llama.cpp, loaded without weights (`vocab_only`), for the grammar engine.
final class GrammarVocabulary: @unchecked Sendable {
    let model: OpaquePointer
    let vocab: OpaquePointer
    let count: Int

    init?(url: URL) {
        llama_backend_init()
        var parameters = llama_model_default_params()
        parameters.vocab_only = true
        guard let model = llama_model_load_from_file(url.path, parameters),
              let vocab = llama_model_get_vocab(model) else { return nil }
        self.model = model
        self.vocab = vocab
        self.count = Int(llama_vocab_n_tokens(vocab))
    }

    deinit { llama_model_free(model) }

    /// Whether llama.cpp parses this grammar.
    func accepts(_ gbnf: String) -> Bool {
        guard let sampler = llama_sampler_init_grammar(vocab, gbnf, "root") else { return false }
        llama_sampler_free(sampler)
        return true
    }
}

/// One grammar state per generation (the processor factory makes a fresh one each time).
final class GrammarState: @unchecked Sendable {
    let sampler: UnsafeMutablePointer<llama_sampler>
    init?(_ vocabulary: GrammarVocabulary, gbnf: String) {
        guard let sampler = llama_sampler_init_grammar(vocabulary.vocab, gbnf, "root") else { return nil }
        self.sampler = sampler
    }
    init(cloning other: GrammarState) { sampler = llama_sampler_clone(other.sampler) }
    deinit { llama_sampler_free(sampler) }
}

/// Greedy decoding under the grammar, checked lazily as llama.cpp's own tools do: when the most likely token is
/// allowed the logits pass unchanged; otherwise every token the grammar rejects is masked out.
struct GrammarLogitProcessor: LogitProcessor {
    let vocabulary: GrammarVocabulary
    let state: GrammarState

    func copy() -> GrammarLogitProcessor {
        GrammarLogitProcessor(vocabulary: vocabulary, state: GrammarState(cloning: state))
    }

    mutating func prompt(_ prompt: MLXArray) {}

    func process(logits: MLXArray) -> MLXArray {
        let best = argMax(logits, axis: -1).item(Int.self)
        if best < vocabulary.count, allowed(best) { return logits }
        let size = logits.dim(-1)
        let values = logits.asType(.float32).reshaped([size]).asArray(Float.self)
        let usable = min(size, vocabulary.count)
        var candidates = (0..<usable).map { llama_token_data(id: llama_token($0), logit: values[$0], p: 0) }
        candidates.withUnsafeMutableBufferPointer { buffer in
            var array = llama_token_data_array(data: buffer.baseAddress, size: usable, selected: -1, sorted: false)
            llama_sampler_apply(state.sampler, &array)
        }
        var mask = [Float](repeating: -Float.infinity, count: size)
        for candidate in candidates where candidate.logit.isFinite { mask[Int(candidate.id)] = 0 }
        return logits + MLXArray(mask).reshaped(logits.shape).asType(logits.dtype)
    }

    mutating func didSample(token: MLXArray) {
        let id = token.reshaped([-1])[0].item(Int.self)
        guard id < vocabulary.count else { return }
        llama_sampler_accept(state.sampler, llama_token(id))
    }

    private func allowed(_ id: Int) -> Bool {
        var one = llama_token_data(id: llama_token(id), logit: 0, p: 0)
        return withUnsafeMutablePointer(to: &one) { pointer in
            var array = llama_token_data_array(data: pointer, size: 1, selected: -1, sorted: false)
            llama_sampler_apply(state.sampler, &array)
            return pointer.pointee.logit.isFinite
        }
    }
}

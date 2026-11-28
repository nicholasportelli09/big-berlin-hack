import Foundation
import SummitContract

/// Builds the exact prompt text Qwen3.5's own chat template makes (the `tokenizer.chat_template` inside the GGUF),
/// with thinking off. The fine-tuned adapters were trained on this text, so it must match character for character;
/// `PromptBuilderTests` compare it with prompts rendered by `llama-server --jinja` (Tests/.../Fixtures).
///
/// We build it in Swift because the iPhone llama.cpp library only exposes `llama.h`, which cannot run a Jinja
/// template with tools.
public enum PromptBuilder {
    static let toolInstructions = """
        \n\nIf you choose to call a function ONLY reply in the following format with NO suffix:\n\n<tool_call>\n\
        <function=example_function_name>\n<parameter=example_parameter_1>\nvalue_1\n</parameter>\n\
        <parameter=example_parameter_2>\nThis is the value for the second parameter\nthat can span\n\
        multiple lines\n</parameter>\n</function>\n</tool_call>\n\n<IMPORTANT>\nReminder:\n\
        - Function calls MUST follow the specified format: an inner <function=...></function> block must be \
        nested within <tool_call></tool_call> XML tags\n- Required parameters MUST be specified\n\
        - You may provide optional reasoning for your function call in natural language BEFORE the function \
        call, but NOT after\n- If there is no function call available, answer the question like normal with \
        your current knowledge and do not tell the user about function calls\n</IMPORTANT>
        """

    /// The text that starts the model's answer when thinking is off.
    public static let assistantStart = "<|im_start|>assistant\n<think>\n\n</think>\n\n"
    /// Generation stops here.
    public static let endOfTurn = "<|im_end|>"

    /// The part of a rendered prompt that is the same for every request of one role (system prompt and tool
    /// list, up to and including the last `<|im_start|>user\n`). Engines save the model state after it once and
    /// reuse it, so only the user's sentence is read per request. nil when the prompt has no user turn.
    public static func cacheablePrefix(of prompt: String) -> String? {
        guard let r = prompt.range(of: "<|im_start|>user\n", options: .backwards) else { return nil }
        return String(prompt[..<r.upperBound])
    }

    /// - Parameters:
    ///   - system: the specialist's prompt (`shared/prompts/<name>.txt`), sent unchanged.
    ///   - user: the transcript (or the vision interpreter's built input).
    ///   - tools: schema entries from `ToolSchema.definitions(for:)`; empty for the router (labels only).
    public static func render(system: String, user: String, tools: [JSONValue] = []) -> String {
        var out = "<|im_start|>system\n"
        let systemText = system.trimmingCharacters(in: .whitespacesAndNewlines)
        if tools.isEmpty {
            out += systemText
        } else {
            out += "# Tools\n\nYou have access to the following functions:\n\n<tools>"
            for tool in tools { out += "\n" + tool.pythonStyleJSON() }
            out += "\n</tools>" + toolInstructions
            if !systemText.isEmpty { out += "\n\n" + systemText }
        }
        out += "<|im_end|>\n"
        out += "<|im_start|>user\n" + user.trimmingCharacters(in: .whitespacesAndNewlines) + "<|im_end|>\n"
        out += assistantStart
        return out
    }
}

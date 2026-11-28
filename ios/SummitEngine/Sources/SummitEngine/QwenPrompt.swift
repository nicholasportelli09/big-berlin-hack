import Foundation

enum QwenPrompt {
    // One system/user turn of the Qwen3.5 chat template with enable_thinking=false, as llama-server --jinja
    // (b12359) renders it. The template trims every message and leaves out the system turn when there is no
    // system message. A photo goes where llama-server puts an image part sent after the text part: its media
    // marker follows the text directly. The upstream tool footer is part of the rendered prompt.
    // https://huggingface.co/Qwen/Qwen3.5-2B/blob/main/chat_template.jinja
    static func render(system: String, user: String, tools: [String], mediaMarker: String?) -> String {
        // Keep a transcript or a photo description from injecting a chat control token.
        var content = user.trimmingCharacters(in: .whitespacesAndNewlines)
            .replacingOccurrences(of: "<|", with: "< |")
            .replacingOccurrences(of: "\u{0}", with: "")
        if let mediaMarker { content += mediaMarker }
        return prefix(system: system, tools: tools)
            + "\(content)<|im_end|>\n"
            + "<|im_start|>assistant\n<think>\n\n</think>\n\n"
    }

    /// Everything before the user's text, the same for every request of a role.
    static func prefix(system: String, tools: [String]) -> String {
        let instructions = systemInstructions(system: system, tools: tools)
        return (instructions.isEmpty ? "" : "<|im_start|>system\n\(instructions)<|im_end|>\n") + "<|im_start|>user\n"
    }

    private static func systemInstructions(system: String, tools: [String]) -> String {
        let instructions = system.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !tools.isEmpty else { return instructions }
        let toolList = tools.joined(separator: "\n")
        let suffix = instructions.isEmpty ? "" : "\n\n" + instructions
        return """
        # Tools

        You have access to the following functions:

        <tools>
        \(toolList)
        </tools>

        If you choose to call a function ONLY reply in the following format with NO suffix:

        <tool_call>
        <function=example_function_name>
        <parameter=example_parameter_1>
        value_1
        </parameter>
        <parameter=example_parameter_2>
        This is the value for the second parameter
        that can span
        multiple lines
        </parameter>
        </function>
        </tool_call>

        <IMPORTANT>
        Reminder:
        - Function calls MUST follow the specified format: an inner <function=...></function> block must be nested within <tool_call></tool_call> XML tags
        - Required parameters MUST be specified
        - You may provide optional reasoning for your function call in natural language BEFORE the function call, but NOT after
        - If there is no function call available, answer the question like normal with your current knowledge and do not tell the user about function calls
        </IMPORTANT>\(suffix)
        """
    }
}

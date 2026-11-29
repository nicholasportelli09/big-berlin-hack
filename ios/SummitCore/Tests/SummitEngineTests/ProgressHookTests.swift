import Foundation
import SummitCore
import Testing

/// The app's progress lines: `handle(transcript:onRouted:)` reports the router's labels before the specialists run,
/// `assess(photo:...onStep:)` reports "interpret" before the interpreter; neither changes the turn.
@Suite(.enabled(if: PipelinePaths.hasPacks)) struct ProgressHooks {
    typealias K = ScriptedModel.Key
    static let said = "my friend fell into a crevasse and he is not moving"

    final class Heard: @unchecked Sendable {
        private let lock = NSLock()
        private var items: [String] = []
        func add(_ s: String) { lock.withLock { items.append(s) } }
        var all: [String] { lock.withLock { items } }
    }

    @Test func routedLabelsComeBeforeTheTurnEnds() async throws {
        let model = ScriptedModel(answers: [K(.router, Self.said): "emergency", K(.emergency, Self.said): ""])
        let pipeline = try SummitPipeline(model: model, describer: FakeDescriber(text: ""),
                                          resources: PipelinePaths.resources, location: FixedLocation.hornliHut)
        let heard = Heard()
        let with = await pipeline.handle(transcript: Self.said, onRouted: { heard.add($0.joined(separator: " ")) })
        let without = await pipeline.handle(transcript: Self.said)
        #expect(heard.all == ["emergency"])
        #expect(with.pageCalls.map(\.name) == without.pageCalls.map(\.name))
    }

    @Test func emptyTranscriptReportsNoRoute() async throws {
        let pipeline = try SummitPipeline(model: ScriptedModel(answers: [:]), describer: FakeDescriber(text: ""),
                                          resources: PipelinePaths.resources, location: FixedLocation.hornliHut)
        let heard = Heard()
        _ = await pipeline.handle(transcript: "  ", onRouted: { heard.add($0.joined(separator: " ")) })
        #expect(heard.all.isEmpty)
    }

    @Test func photoReportsTheInterpreterStep() async throws {
        let pipeline = try SummitPipeline(model: ScriptedModel(answers: [:]),
                                          describer: FakeDescriber(text: "ground: snow\nshapes: a crack\npeople: none"),
                                          resources: PipelinePaths.resources, location: FixedLocation.hornliHut)
        let heard = Heard()
        _ = await pipeline.assess(photo: Data([0xFF, 0xD8]), said: "check this", onStep: { heard.add($0) })
        #expect(heard.all == ["interpret"])
    }
}

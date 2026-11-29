import Foundation
import SummitInference
import SummitPartners
import SummitTools
import SummitVision
import SummitVoice

/// What the backend decided for one turn, in the shape the app's `CommandPipeline` needs
/// (`ios/Summit/Voice/Pipeline.swift`: a transcript and the tool calls to run, in order).
///
/// The app runs `pageCalls` on the terrain page in order, then speaks `sentence` when it is non-nil, *instead of*
/// the page's last `say`; when `sentence` is nil the page's `say` is the answer. Never both, so nothing is said
/// twice (the avalanche answer is drawn by the page and spoken by the backend).
public struct TurnPlan: Sendable {
    public struct Step: Sendable {
        /// The checked tool call.
        public let call: ToolCall
        /// True: send it to the terrain page (`window.summit.apply`), which draws and may say something.
        public let toPage: Bool
        /// What the backend answered itself (spoken text, cards, report); nil for page-only steps.
        public let output: ToolOutput?
    }

    public let transcript: String?
    public let steps: [Step]
    /// What to say, from the backend's own answers (empty when the page's `say` is the answer).
    public let spoken: String
    /// The fixed sentence when no tool fits ("I can help with ..."), or when the input was not understood.
    public let fallback: String?
    public let trace: [TraceStep]
    /// Quotes from the Tavily trip briefing about the places this turn is about, dated and labelled "not checked by
    /// the team". Shown under the answer, never spoken. Always empty in an emergency.
    public var webCards: [InfoCard] = []

    /// The calls for the page, in order (what the app's `Turn.calls` holds).
    public var pageCalls: [ToolCall] { steps.filter(\.toPage).map(\.call) }
    public var cards: [InfoCard] {
        steps.flatMap { $0.output?.actions ?? [] }.compactMap { if case .card(let c) = $0 { return c }; return nil }
    }
    public var emergency: EmergencyReport? {
        steps.flatMap { $0.output?.actions ?? [] }.compactMap {
            if case .emergency(let r) = $0 { return r }; return nil
        }.first
    }
    /// The sentence the voice should say: the backend's answer, else the fallback (the page's `say` otherwise).
    public var sentence: String? {
        let s = [spoken, fallback ?? ""].first { !$0.isEmpty }
        return s.map(Wording.check)
    }
}

/// The backend's turn logic: transcript -> router -> specialist(s) -> checked calls -> local tools. The models
/// only pick; every spoken word comes from a tool or a fixed sentence.
public actor SummitPipeline {
    let model: LanguageModel
    let describer: ImageDescriber
    let schema: ToolSchema
    let catalog: SpecialistCatalog
    let router: TaskRouter
    let runner: SpecialistRunner
    let tools: ToolRegistry
    let context: ToolContext
    let bulletin: BulletinStore
    let prompts: [RouteLabel: String]
    let briefing: @Sendable () -> TripBriefing?

    /// With the app's models: `ModelManager` answers the router and specialists, and runs the photo describer.
    public init(models: ModelManager, resources: SummitResources, location: LocationProvider,
                briefing: @escaping @Sendable () -> TripBriefing? = { nil },
                now: @escaping @Sendable () -> Date = { Date() }) throws {
        let instruction = (try? resources.text("shared/prompts/vision_describer.txt")) ?? ""
        let describer = Self.photoDescriber(models: models, resources: resources,
                                            describer: ManagerDescriber(manager: models, instruction: instruction))
        try self.init(model: models, describer: describer,
                      resources: resources, location: location, briefing: briefing, now: now)
    }

    /// The camera's photo step, as `summit-models.json` (`vision.photo_check`) or `SUMMIT_PHOTO_CHECK` says: the
    /// yes/no check (`shared/vision_yesno/`), else the free describer. The describer stays when the switch is off,
    /// when the check's files do not load, or as the check's fallback.
    static func photoDescriber(models: ModelManager, resources: SummitResources, describer: ImageDescriber,
                               environment: [String: String] = ProcessInfo.processInfo.environment)
        -> ImageDescriber {
        guard let point = models.photoCheck(environment: environment).operatingPoint,
              let check = try? YesNoPhotoCheck(resources: resources), check.noneMin[point] != nil else {
            return describer
        }
        return YesNoDescriber(manager: models, check: check, point: point, fallback: describer)
    }

    /// With any model and describer (tests use `ScriptedModel` and a fake describer).
    public init(model: LanguageModel, describer: ImageDescriber, resources: SummitResources,
                location: LocationProvider, briefing: @escaping @Sendable () -> TripBriefing? = { nil },
                now: @escaping @Sendable () -> Date = { Date() }) throws {
        let schema = try resources.loadSchema()
        let catalog = try resources.loadCatalog()
        let data = RegionData(resources: resources)
        self.model = model
        self.describer = describer
        self.schema = schema
        self.catalog = catalog
        router = TaskRouter(model: model, systemPrompt: try resources.text(catalog.router.promptPath))
        runner = SpecialistRunner(model: model, schema: schema, fixedReply: catalog.noneReply)
        tools = ToolRegistry.summit(schema: schema, data: data)
        context = ToolContext(resources: resources, location: location, now: now, data: data)
        bulletin = BulletinStore(data: data)
        var prompts: [RouteLabel: String] = [:]
        for label in [RouteLabel.controller, .emergency, .knowledge, .vision] {
            if let spec = catalog.spec(for: label), let text = try? resources.text(spec.promptPath) {
                prompts[label] = text
            }
        }
        self.prompts = prompts
        self.briefing = briefing
    }

    // MARK: Speech

    /// One spoken turn.
    /// `onRouted` hears the router's labels ("emergency", "controller", ...) as soon as it has decided, before the
    /// specialists run (for the app's "what is happening" line); it changes nothing in the turn.
    public func handle(transcript raw: String, onRouted: (@Sendable ([String]) -> Void)? = nil) async -> TurnPlan {
        var turn = TurnBuilder(transcript: raw)
        let transcript = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !transcript.isEmpty else { return turn.fallback(Wording.didNotUnderstand).build() }
        let start = ContinuousClock.now
        let decision: TaskRouter.Decision
        do {
            decision = try await router.route(transcript)
        } catch {
            turn.trace("router", "error: \(error)", start)
            return turn.fallback(Wording.didNotUnderstand).build()
        }
        turn.trace("router", decision.raw, start)
        onRouted?(decision.labels.map(\.rawValue))
        for label in decision.labels {
            switch label {
            case .none:
                if decision.labels == [.none] { turn.fallback(catalog.noneReply) }
            case .vision:
                // No photo yet: the page opens the camera; the photo comes back through `assess(photo:)`.
                turn.step(ToolCall(name: "analyze_camera"), toPage: true, output: nil)
            case .controller, .emergency, .knowledge:
                await runSpecialist(label, input: transcript, alone: decision.labels.count == 1, turn: &turn)
            }
        }
        // Two specialists that both found nothing for them: the fixed sentence, not silence.
        if turn.steps.isEmpty && turn.fallbackText == nil && turn.sentences.isEmpty { turn.fallback(catalog.noneReply) }
        return withWebCards(turn.build())
    }

    /// Speech audio in: speech recognition, then `handle(transcript:)`.
    public func handle(audio: AudioChunk, speechToText: SpeechToText) async -> TurnPlan {
        let start = ContinuousClock.now
        do {
            let heard = try await speechToText.transcribe(audio)
            var plan = await handle(transcript: heard.text)
            plan = TurnPlan(transcript: plan.transcript, steps: plan.steps, spoken: plan.spoken,
                            fallback: plan.fallback,
                            trace: [TraceStep(stage: "asr", output: heard.text, milliseconds: millisecondsSince(start))]
                                + plan.trace,
                            webCards: plan.webCards)
            return plan
        } catch {
            var turn = TurnBuilder(transcript: nil)
            turn.trace("asr", "error: \(error)", start)
            return turn.fallback(Wording.didNotUnderstand).build()
        }
    }

    // MARK: Camera

    /// A camera photo: the describer sees it, the vision interpreter decides with the user's words, place, goal
    /// and today's avalanche danger, and the page marks the hazard (and reroutes when told to).
    /// `onStep` hears "interpret" once the photo has been looked at and the interpreter starts (for the app's
    /// progress line); it changes nothing in the turn.
    public func assess(photo: Data, said: String?, goal: String? = nil, cameFrom: String? = nil,
                       onStep: (@Sendable (String) -> Void)? = nil) async -> TurnPlan {
        var turn = TurnBuilder(transcript: said)
        let start = ContinuousClock.now
        let description: String
        do {
            let described = try await describer.describeWithNote(photo)
            description = described.text
            turn.trace("vision_describer", description, start)
            if let note = described.note { turn.trace("vision_yesno", note, start) }
        } catch {
            turn.trace("vision_describer", "error: \(error)", start)
            return turn.fallback(Wording.notBuiltYet).build()
        }
        onStep?("interpret")
        let position = try? await context.location.current()
        let near = position.flatMap { p in
            (try? context.data.places())?.nearest(to: (p.latitude, p.longitude))
                .flatMap { $0.distanceM <= Self.nearMaxM ? $0.place.name : nil }
        }
        let danger = await bulletin.visionDangerValue(place: PlaceIndex.myPosition, context: context)
        let input = InterpreterInput(said: said, description: description, near: near, goal: goal,
                                     cameFrom: cameFrom, avalancheDanger: danger)
        await runSpecialist(.vision, input: input.rendered, alone: true, turn: &turn,
                            fillReroute: (goal: goal, cameFrom: cameFrom))
        return turn.build()
    }

    // MARK: Trip briefing

    private static let placeArguments = ["place", "from", "to", "via", "route"]

    /// Adds the stored web quotes about the places and routes in the turn's calls.
    private func withWebCards(_ plan: TurnPlan) -> TurnPlan {
        guard !plan.steps.contains(where: { $0.call.name == "create_emergency_report" }) else { return plan }
        let places = plan.steps.flatMap { step in Self.placeArguments.compactMap { step.call[$0]?.stringValue } }
        guard !places.isEmpty, let briefing = briefing() else { return plan }
        var out = plan
        out.webCards = briefing.cards(about: places, now: context.now())
        return out
    }

    // MARK: Specialists and tools

    private func runSpecialist(_ label: RouteLabel, input: String, alone: Bool, turn: inout TurnBuilder,
                               fillReroute: (goal: String?, cameFrom: String?)? = nil) async {
        let start = ContinuousClock.now
        guard let spec = catalog.spec(for: label), let prompt = prompts[label] else {
            turn.trace(label.rawValue, "error: no specialist or prompt", start)
            await failed(label, saying: Wording.notBuiltYet, turn: &turn)
            return
        }
        let result: SpecialistRunner.Result
        do {
            result = try await runner.run(spec, systemPrompt: prompt, input: input)
        } catch {
            turn.trace(label.rawValue, "error: \(error)", start)
            // A turn the user cancelled is not a failed emergency.
            if error is CancellationError || Task.isCancelled {
                turn.fallback(Wording.didNotUnderstand)
            } else {
                await failed(label, saying: Wording.didNotUnderstand, turn: &turn)
            }
            return
        }
        turn.trace(label.rawValue, result.raw, start)
        switch result.outcome {
        case .calls(let calls):
            for var call in calls {
                if let fill = fillReroute { call = withReroute(call, goal: fill.goal, cameFrom: fill.cameFrom) }
                await runTool(call, turn: &turn)
            }
        case .reply:
            if label == .emergency {
                await failed(label, saying: catalog.noneReply, turn: &turn)
            } else if alone {
                turn.fallback(catalog.noneReply)
            }
        case .invalid(let reason):
            turn.trace("\(label.rawValue).check", reason, start)
            await failed(label, saying: Wording.didNotUnderstand, turn: &turn)
        }
    }

    /// A specialist gave no usable call. For an emergency the screen opens anyway, with a report that states only
    /// what is known without the model: the GPS fix, the time and the user's own words ("other", every other field
    /// left out, so the script says "unknown"). Nothing is sent: sharing still needs the user's confirmation.
    private func failed(_ label: RouteLabel, saying sentence: String, turn: inout TurnBuilder) async {
        guard label == .emergency else {
            turn.fallback(sentence)
            return
        }
        turn.trace("emergency.fallback", "specialist failed, minimal report", .now)
        await runTool(Self.minimalEmergencyReport, turn: &turn)
    }

    static let minimalEmergencyReport = ToolCall(name: "create_emergency_report",
                                                 arguments: [JSONMember("incident_type", .string("other"))])

    /// `go_around` / `turn_back` without `reroute_to`: add the goal (go around) or the place the user came from
    /// (turn back), so the page can trace the new route. Only enum places are added.
    func withReroute(_ call: ToolCall, goal: String?, cameFrom: String?) -> ToolCall {
        guard call.name == "assess_hazards", call["reroute_to"] == nil else { return call }
        let decision = HazardTools().reroute(for: call, cameFrom: cameFrom, goal: goal)
        guard let place = decision.destination else { return call }
        let filled = ToolCall(name: call.name, arguments: call.arguments + [JSONMember("reroute_to", .string(place))])
        return (try? schema.validate(filled)) != nil ? filled : call
    }

    private func runTool(_ call: ToolCall, turn: inout TurnBuilder) async {
        let start = ContinuousClock.now
        do {
            let output = try await tools.run(call, context: context.with(transcript: turn.transcript))
            let toPage = output.actions.contains(.map(call))
            turn.trace("tool:\(call.name)", output.spoken, start)
            turn.step(call, toPage: toPage, output: output)
        } catch ToolError.notImplemented(let tool, let owner) {
            turn.trace("tool:\(call.name)", "not built: \(tool) (\(owner))", start)
            turn.fallback(Wording.notBuiltYet)
        } catch {
            turn.trace("tool:\(call.name)", "error: \(error)", start)
            // The page can still draw and speak these itself: keep its half when the backend half fails.
            let pageCanAnswer = Self.pageAnswered.contains(call.name)
            if pageCanAnswer { turn.step(call, toPage: true, output: nil) }
            if let location = error as? LocationError {
                turn.sentence(location.spoken)  // the position is the problem: say so, over the page's sentence
            } else if !pageCanAnswer {
                turn.fallback(Wording.didNotUnderstand)
            }
        }
    }

    /// Tools the terrain page answers by itself as well (their handlers return `.map(call)`).
    static let pageAnswered: Set<String> = ["get_avalanche_forecast", "assess_hazards", "create_emergency_report"]

    /// The nearest place is only named within this distance (as the emergency report does).
    static let nearMaxM = EmergencyTools.nearestPlaceMaxM
}

/// Collects one turn.
struct TurnBuilder {
    let transcript: String?
    var steps: [TurnPlan.Step] = []
    var sentences: [String] = []
    var fallbackText: String?
    var traces: [TraceStep] = []

    init(transcript: String?) { self.transcript = transcript }

    mutating func step(_ call: ToolCall, toPage: Bool, output: ToolOutput?) {
        steps.append(TurnPlan.Step(call: call, toPage: toPage, output: output))
        if let spoken = output?.spoken.trimmingCharacters(in: .whitespacesAndNewlines), !spoken.isEmpty,
           !sentences.contains(spoken) {
            sentences.append(spoken)
        }
    }

    /// A sentence of the backend's own (e.g. the GPS problem), spoken like a tool's answer.
    mutating func sentence(_ text: String) {
        if !sentences.contains(text) { sentences.append(text) }
    }

    @discardableResult
    mutating func fallback(_ text: String) -> TurnBuilder {
        if fallbackText == nil { fallbackText = text }
        return self
    }

    mutating func trace(_ stage: String, _ output: String, _ start: ContinuousClock.Instant) {
        traces.append(TraceStep(stage: stage, output: output, milliseconds: millisecondsSince(start)))
    }

    func build() -> TurnPlan {
        // The fallback ("did not get that") only when nothing at all came of the turn: a failed second half of
        // a two-part request must not replace the half that worked (the failure is in the trace).
        TurnPlan(transcript: transcript, steps: steps, spoken: Wording.check(sentences.joined(separator: " ")),
                 fallback: steps.isEmpty && sentences.isEmpty ? fallbackText : nil, trace: traces)
    }
}

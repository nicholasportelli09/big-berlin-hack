import SwiftUI

struct SummitHome: View {
    @Bindable var model: SummitModel
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.scenePhase) private var scenePhase
    @FocusState private var writingCommand: Bool
    @State private var command = ""
    @State private var voice = VoiceInput()
    @State private var pressStarted: Date?
    @State private var finishingPress = false
    @State private var loadingTimeout: Task<Void, Never>?
    @State private var locationRequested = false

    var body: some View {
        ZStack {
            SummitStyle.ink.ignoresSafeArea()
            TerrainView(bridge: model.terrain)
                .ignoresSafeArea()
                .accessibilityLabel("Zermatt terrain")
            VStack(spacing: 0) {
                LinearGradient(colors: [SummitStyle.ink.opacity(0.94), SummitStyle.ink.opacity(0.20), .clear],
                               startPoint: .top, endPoint: .bottom)
                    .frame(height: 235)
                Spacer()
                LinearGradient(colors: [.clear, SummitStyle.ink.opacity(0.94)],
                               startPoint: .top, endPoint: .bottom)
                    .frame(height: 280)
            }
            .ignoresSafeArea()
            .allowsHitTesting(false)

            if !model.terrain.ready {
                mapStatus
            }
            chrome
        }
        .foregroundStyle(.white)
        .animation(reduceMotion ? nil : .easeOut(duration: 0.22), value: model.cameraResult?.id)
        .animation(reduceMotion ? nil : .easeOut(duration: 0.22), value: model.route == nil)
        .fullScreenCover(isPresented: $model.showsCamera) { CameraScreen(model: model) }
        .fullScreenCover(item: $model.report) { EmergencyScreen(report: $0, model: model) }
        .sheet(isPresented: $model.showsBulletin) { BulletinSheet(bulletin: model.bulletin, here: model.bulletinHere) }
        .sheet(isPresented: $model.showsLayers) { LayersSheet(model: model) }
        .task { await model.preload() }
        .onAppear { model.keepScreenAwake() }
        .task {
            guard DemoSettings.showTaps else { return }
            try? await Task.sleep(for: .milliseconds(500))
            TapRipple.install()
        }
        .task { startLoadingTimeout() }
        .onChange(of: model.terrain.ready) { _, ready in
            if ready {
                loadingTimeout?.cancel()
                Task {
                    await updateCover()
                    await updateMapPosition()
                }
            }
        }
        .onChange(of: model.cameraResult?.id) { _, _ in Task { await updateCover() } }
        .onChange(of: model.route == nil) { _, _ in Task { await updateCover() } }
        .onChange(of: reduceMotion) { _, _ in Task { await updateCover() } }
        .onChange(of: model.position) { _, _ in Task { await updateMapPosition() } }
        .onChange(of: scenePhase) { _, phase in
            if phase == .background {
                voice.cancel()
                model.location.stop()
            }
            else if phase == .active, !model.isDemo, locationRequested || model.report != nil { model.location.start() }
        }
        .onChange(of: voice.error) { _, error in
            if let error { model.error = error }
        }
        .onChange(of: model.showsCamera) { _, visible in
            if visible { voice.cancel() }
        }
        .onChange(of: model.report?.id) { _, report in
            if report != nil { voice.cancel() }
        }
    }

    private var chrome: some View {
        VStack(spacing: 10) {
            HStack {
                SummitWordmark()
                Spacer()
                OfflineBadge()
            }
            HStack(spacing: 10) {
                Button { model.showsBulletin = true } label: { bulletinCard }
                    .buttonStyle(.plain)
                    .accessibilityIdentifier("avalancheBulletin")
                Button {
                    writingCommand = false
                    model.beginEmergency()
                } label: {
                    Text("SOS")
                        .font(.system(.footnote, design: .monospaced, weight: .bold))
                        .tracking(1)
                        .frame(width: 56, height: 56)
                        .background(Color(red: 0.54, green: 0.11, blue: 0.13), in: RoundedRectangle(cornerRadius: 16))
                        .overlay(RoundedRectangle(cornerRadius: 16).strokeBorder(SummitStyle.red.opacity(0.65)))
                }
                .buttonStyle(.plain)
                .accessibilityLabel("Emergency report")
            }

            if let result = model.cameraResult {
                resultCard(result)
            }

            Spacer(minLength: 6)

            if !writingCommand {
                HStack {
                    if model.terrain.ready {
                        Text("© swisstopo")
                            .font(.system(.caption2, design: .monospaced))
                            .foregroundStyle(SummitStyle.muted)
                            .padding(7)
                            .instrumentPanel(radius: 12)
                            .frame(maxHeight: .infinity, alignment: .bottom)
                    }
                    Spacer()
                    if model.terrain.ready { mapControls }
                }
                .frame(height: model.terrain.ready ? 156 : 0)
                if let point = model.terrain.picked {
                    pickedCard(point)
                }
            }

            if voice.state != .idle {
                recordingCard
            } else if model.commandBusy {
                answeringCard
            } else if let route = model.route, model.cameraResult != nil {
                suggestedRoute(route)
            } else if let notice = model.terrainNotice ?? model.error {
                feedbackCard(ContentAnswer("SUMMIT", notice), heard: model.error == nil ? nil : model.heard, dismiss: {
                    model.terrainNotice = nil
                    model.error = nil
                    model.heard = nil
                })
            } else if let answer = model.answer {
                feedbackCard(answer, heard: model.heard, dismiss: { model.dismissAnswer() })
            }

            if !writingCommand && model.cameraResult == nil {
                Button {
                    model.openCamera()
                } label: {
                    HStack(spacing: 10) {
                        Image(systemName: "camera").font(.system(size: 21, weight: .semibold))
                        Text("Camera").font(.headline)
                        Spacer()
                        Image(systemName: "chevron.right").font(.system(size: 13, weight: .semibold))
                    }
                    .foregroundStyle(SummitStyle.ink)
                    .padding(.horizontal, 18)
                    .frame(minHeight: 56)
                    .background(SummitStyle.ice, in: RoundedRectangle(cornerRadius: 20))
                }
                .buttonStyle(.plain)
                .accessibilityIdentifier("openCamera")
            }

            commandBar
        }
        .padding(.horizontal, 16)
        .padding(.top, 4)
        .padding(.bottom, 7)
    }

    private var bulletinCard: some View {
        HStack(spacing: 10) {
            Text(model.bulletin?.level.map(String.init) ?? "–")
                .font(.system(.title2, design: .monospaced, weight: .semibold))
                .foregroundStyle(model.bulletin?.level == 5 ? .white : SummitStyle.ink)
                .frame(width: 42, height: 42)
                .background(BulletinSheet.levelColor(model.bulletin?.level), in: RoundedRectangle(cornerRadius: 11))
            VStack(alignment: .leading, spacing: 3) {
                Text(model.bulletin.map { "Avalanche · \($0.levelName)" } ?? "Avalanche bulletin")
                    .font(.subheadline.weight(.semibold))
                // Film plates are set before the bundled bulletin's end of validity, so they show its issue line.
                let expired = model.bulletin?.expired == true && !DemoSettings.film
                Text(model.bulletin.map { expired ? "SLF · Expired · \(AvalancheBulletin.swissDate($0.publicationTime))" : $0.issueLine } ?? "No bulletin bundled")
                    .font(.system(.caption2, design: .monospaced))
                    .foregroundStyle(expired ? SummitStyle.amber : SummitStyle.muted)
            }
            .multilineTextAlignment(.leading)
            Spacer(minLength: 0)
            Image(systemName: "chevron.right")
                .font(.system(size: 10, weight: .semibold))
                .foregroundStyle(SummitStyle.muted)
        }
        .padding(8)
        .padding(.trailing, 5)
        .frame(maxWidth: .infinity, minHeight: 56)
        .instrumentPanel(radius: 16)
    }

    private var mapControls: some View {
        VStack(spacing: 6) {
            Button {
                Task { await model.terrain.northUp() }
            } label: {
                VStack(spacing: 2) {
                    Image(systemName: "location.north.fill").font(.system(size: 11, weight: .semibold))
                        .foregroundStyle(SummitStyle.ice)
                    Text("\(model.terrain.bearing)°").font(.system(.caption2, design: .monospaced))
                }
                .frame(width: 48, height: 48)
                .instrumentPanel()
            }
            .buttonStyle(.plain)
            .accessibilityLabel("North up")
            MapIconButton(icon: "location", label: "Locate me") { locate() }
            MapIconButton(icon: "square.3.layers.3d", label: "Map layers") { model.showsLayers = true }
        }
    }

    private var commandBar: some View {
        HStack(spacing: 10) {
            let listening = voice.state == .listening
            Group {
                Image(systemName: "mic")
                    .font(.system(size: 20, weight: .medium))
                    .frame(width: 48, height: 48)
                    .foregroundStyle(listening ? SummitStyle.ink : SummitStyle.ice)
            }
            .background(listening ? SummitStyle.ice : Color.clear, in: RoundedRectangle(cornerRadius: 20))
            .instrumentPanel()
            .contentShape(Rectangle())
            .accessibilityLabel("Push to talk")
            .accessibilityHint(listening ? "Finish recording" : "Hold to record or tap to start")
            .accessibilityAddTraits(.isButton)
            .accessibilityAction { toggleVoice() }
            .gesture(DragGesture(minimumDistance: 0).onChanged { _ in
                guard pressStarted == nil else { return }
                pressStarted = .now
                finishingPress = voice.state == .listening || voice.state == .starting
                if !finishingPress { beginVoice() }
            }.onEnded { _ in
                let held = pressStarted.map { Date.now.timeIntervalSince($0) >= 0.3 } ?? false
                pressStarted = nil
                if finishingPress || held { finishVoice() }
            })
            HStack(spacing: 0) {
                TextField("Ask SUMMIT", text: $command)
                    .textInputAutocapitalization(.sentences)
                    .submitLabel(.send)
                    .focused($writingCommand)
                    .onSubmit(submit)
                    .accessibilityIdentifier("commandInput")
                    .padding(.leading, 13)
                if model.commandBusy {
                    ProgressView().tint(SummitStyle.ice)
                        .frame(width: 44, height: 48)
                } else {
                    Button(action: submit) {
                        Image(systemName: "arrow.up.circle.fill")
                            .font(.system(size: 25))
                            .frame(width: 44, height: 48)
                    }
                    .accessibilityLabel("Send command")
                    .opacity(command.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? 0.45 : 1)
                    .disabled(command.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                    .foregroundStyle(SummitStyle.ice)
                    .buttonStyle(.plain)
                }
            }
            .frame(minHeight: 48)
            .instrumentPanel()
        }
    }

    private var recordingCard: some View {
        VStack(alignment: .leading, spacing: 6) {
            Label(
                voice.state == .finishing ? "Finishing…" : voice.state == .starting ? "Opening microphone…" : "Listening offline",
                systemImage: "waveform"
            )
            .font(.headline)
            .foregroundStyle(SummitStyle.ice)
            Text(AppCopy.approved(voice.transcript) ?? "Release to send, or tap the microphone again.")
                .font(.footnote)
                .foregroundStyle(SummitStyle.muted)
                .lineLimit(3)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(14)
        .instrumentPanel()
        .accessibilityIdentifier("voiceCapture")
    }

    /// The on-device models can take several seconds per command: show what was heard while they work.
    private var answeringCard: some View {
        HStack(alignment: .top, spacing: 12) {
            ProgressView().tint(SummitStyle.ice)
            VStack(alignment: .leading, spacing: 4) {
                if let heard = AppCopy.approved(model.heard) {
                    Text("“\(heard)”")
                        .font(.caption)
                        .italic()
                        .foregroundStyle(SummitStyle.muted)
                        .lineLimit(2)
                }
                Text("Answering offline…").font(.headline)
            }
            Spacer(minLength: 0)
        }
        .padding(14)
        .instrumentPanel()
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("answering")
    }

    private func resultCard(_ result: CameraResult) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .top, spacing: 10) {
                Image(systemName: result.hazard == "none" ? "viewfinder" : "exclamationmark.triangle.fill")
                    .font(.system(size: 22, weight: .medium))
                    .foregroundStyle(SummitStyle.amber)
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 4) {
                    Text(result.title).font(.headline).accessibilityIdentifier("hazardTitle")
                    if let seen = AppCopy.approved(result.assessment.seen) {
                        Text(seen).font(.footnote).foregroundStyle(SummitStyle.muted).lineLimit(3)
                    }
                    if result.isDemo && !DemoSettings.film {
                        Text("Demo assessment")
                            .font(.system(.caption2, design: .monospaced))
                            .foregroundStyle(SummitStyle.amber)
                    } else if result.isLowConfidence {
                        Text("Low confidence · estimated area")
                            .font(.system(.caption2, design: .monospaced))
                            .foregroundStyle(SummitStyle.amber)
                    }
                }
                Spacer(minLength: 0)
                Button {
                    Task { await model.dismissCameraResult() }
                } label: {
                    Image(systemName: "xmark").font(.system(size: 12, weight: .semibold))
                        .foregroundStyle(SummitStyle.muted)
                        .frame(width: 44, height: 44)
                }
                .buttonStyle(.plain)
                .disabled(model.routing)
                .accessibilityLabel("Dismiss camera result")
            }
            if !result.showsPossibleHazard {
                Text("The camera can miss things. Check conditions before proceeding.")
                    .font(.footnote).foregroundStyle(SummitStyle.muted)
            } else if model.route == nil {
                Button {
                    Task { await model.goAround() }
                } label: {
                    HStack(spacing: 8) {
                        if model.routing { ProgressView().tint(SummitStyle.ice) }
                        else { Image(systemName: "arrow.turn.up.right") }
                        Text(model.routing ? "Drawing detour…" : "Go around")
                    }
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(SummitStyle.ice)
                    .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                    .padding(.horizontal, 11)
                    .background(SummitStyle.ice.opacity(0.10), in: RoundedRectangle(cornerRadius: 12))
                }
                .buttonStyle(.plain)
                .disabled(model.routing)
                .accessibilityIdentifier("goAround")
                Text("Check conditions before proceeding.")
                    .font(.footnote).foregroundStyle(SummitStyle.muted)
            }
        }
        .padding(13)
        .instrumentPanel()
    }

    private func suggestedRoute(_ route: TerrainResult.Route) -> some View {
        HStack(alignment: .top, spacing: 12) {
            Image(systemName: "point.topleft.down.to.point.bottomright.curvepath")
                .font(.system(size: 22, weight: .medium))
                .foregroundStyle(SummitStyle.ice)
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 4) {
                Text("Suggested route").font(.headline).accessibilityIdentifier("suggestedRoute")
                Text("\(model.routeDestination ?? "Detour") · \(route.length_m.formatted()) m · ↑\(route.ascent_m.formatted()) m")
                    .font(.system(.caption, design: .monospaced)).foregroundStyle(SummitStyle.ice)
                Text("Check conditions before proceeding.").font(.footnote).foregroundStyle(SummitStyle.muted)
            }
            Spacer(minLength: 0)
        }
        .padding(14)
        .instrumentPanel()
    }

    private func pickedCard(_ point: TerrainPoint) -> some View {
        Button {
            Task { await model.terrain.clearPicked() }
        } label: {
            HStack(spacing: 8) {
                Image(systemName: "mappin")
                Text([AppCopy.approved(point.near), "\(point.elevation_m.formatted()) m",
                      point.slope_deg.map { "\($0)°" }, AppCopy.approved(point.aspect)].compactMap { $0 }.joined(separator: " · "))
                Image(systemName: "xmark")
            }
            .font(.system(.caption, design: .monospaced))
            .padding(.horizontal, 12)
            .frame(minHeight: 44)
            .instrumentPanel()
        }
        .buttonStyle(.plain)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func feedbackCard(_ answer: ContentAnswer, heard: String?, dismiss: @escaping () -> Void) -> some View {
        HStack(alignment: .top, spacing: 8) {
            VStack(alignment: .leading, spacing: 5) {
                if let heard = AppCopy.approved(heard) {
                    Text("“\(heard)”")
                        .font(.caption)
                        .italic()
                        .foregroundStyle(SummitStyle.muted)
                        .lineLimit(2)
                        .accessibilityLabel("You said: \(heard)")
                        .accessibilityIdentifier("heardTranscript")
                }
                Text(answer.title).font(.headline)
                ScrollView {
                    Text(answer.text)
                        .font(.footnote)
                        .foregroundStyle(SummitStyle.muted)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                .scrollBounceBehavior(.basedOnSize)
                .frame(maxHeight: 82)
                .fixedSize(horizontal: false, vertical: true)
                if let source = answer.source {
                    Text(source.host() ?? "Published reference")
                        .font(.caption2).foregroundStyle(SummitStyle.ice)
                }
            }
            Spacer(minLength: 0)
            Button(action: dismiss) {
                Image(systemName: "xmark").font(.system(size: 12, weight: .semibold))
                    .frame(width: 44, height: 44)
            }
            .buttonStyle(.plain)
            .accessibilityLabel("Dismiss answer")
        }
        .padding(12)
        .instrumentPanel()
    }

    private var mapStatus: some View {
        VStack(spacing: 12) {
            if model.terrain.failed {
                Text("The offline terrain could not open.").font(.subheadline)
                Button("Reload map") {
                    model.terrain.reload()
                    startLoadingTimeout()
                }
                .tint(SummitStyle.ice)
            } else {
                ProgressView().tint(SummitStyle.ice)
                Text("Opening offline terrain…").font(.subheadline)
            }
        }
        .padding(16)
        .instrumentPanel()
    }

    private func startLoadingTimeout() {
        loadingTimeout?.cancel()
        loadingTimeout = Task {
            do {
                try await Task.sleep(for: .seconds(12))
                if !model.terrain.ready { model.terrain.didFail() }
            } catch {}
        }
    }

    private func updateCover() async {
        let top: Double = model.cameraResult == nil ? 168 : 289
        let bottom: Double = model.route == nil ? 155 : 170
        await model.terrain.configure(top: top, bottom: bottom, reducedMotion: reduceMotion)
    }

    private func updateMapPosition() async {
        if let position = model.position, position.isWithinTerrain {
            await model.terrain.setPosition(position)
        }
    }

    private func submit() {
        guard !model.commandBusy, !command.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return }
        let transcript = command
        command = ""
        writingCommand = false
        Task { await model.submit(transcript) }
    }

    private func locate() {
        locationRequested = true
        if !model.isDemo { model.location.start() }
        Task {
            guard let position = model.position else {
                model.answer = ContentAnswer("Position", "Waiting for a GPS fix.")
                return
            }
            guard position.isWithinTerrain else {
                model.answer = ContentAnswer("Position", "Your position is outside the bundled Zermatt map.")
                return
            }
            await updateMapPosition()
            _ = try? await model.terrain.apply(ToolCall(name: "fly_to", arguments: ["place": .string("my_position")]))
        }
    }

    private func toggleVoice() {
        if voice.state == .idle { beginVoice() }
        else { finishVoice() }
    }

    private func beginVoice() {
        guard voice.state == .idle, !model.commandBusy else { return }
        writingCommand = false
        model.error = nil
        model.stopSpeaking()
        Task { await voice.begin() }
    }

    private func finishVoice() {
        Task {
            if let transcript = await voice.finish() { await model.submit(transcript) }
        }
    }
}

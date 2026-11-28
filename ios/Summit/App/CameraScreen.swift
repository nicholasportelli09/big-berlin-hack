import SwiftUI

struct CameraScreen: View {
    @Environment(\.dismiss) private var dismiss
    @State private var capture = CameraCapture()
    @State private var isReady = false
    @State private var isChecking = false
    @State private var error: String?
    @State private var frozen: UIImage?
    @State private var captureTask: Task<Void, Never>?

    let model: SummitModel

    private var fixture: UIImage? { Self.fixtureImage }

    private static let fixtureImage: UIImage? = {
        if let path = DemoSettings.cameraPhotoPath, let image = UIImage(contentsOfFile: path) { return image }
        guard let url = Bundle.main.url(forResource: "CameraFixture", withExtension: "jpg") else { return nil }
        return UIImage(contentsOfFile: url.path)
    }()

    private var usesFixture: Bool {
        #if targetEnvironment(simulator)
        true
        #else
        model.usesSamplePhoto
        #endif
    }

    var body: some View {
        ZStack {
            GeometryReader { geometry in
                ZStack {
                    Color.black
                    Group {
                        if let image = frozen ?? (usesFixture ? fixture : nil) {
                            Image(uiImage: image)
                                .resizable()
                                .scaledToFill()
                        } else {
                            LiveCameraPreview(capture: capture)
                        }
                    }
                    .frame(width: geometry.size.width, height: geometry.size.height)
                    .clipped()
                    .accessibilityHidden(true)

                    LinearGradient(colors: [.black.opacity(0.7), .clear, .clear, .black.opacity(0.88)],
                                   startPoint: .top, endPoint: .bottom)
                    FramingGuides()
                        .stroke(SummitStyle.ice.opacity(isChecking ? 0.95 : 0.82), style: StrokeStyle(lineWidth: 2, lineCap: .round))
                        .frame(width: geometry.size.width * 0.79, height: geometry.size.height * 0.46)
                        .accessibilityHidden(true)
                }
            }
            .ignoresSafeArea()

            VStack(spacing: 12) {
                HStack {
                    MapIconButton(icon: "xmark", label: "Close camera") { dismiss() }
                    Spacer()
                    Text("Terrain camera").font(.headline)
                    Spacer()
                    OfflineBadge()
                }
                Spacer()
                if isChecking {
                    HStack(spacing: 12) {
                        ProgressView().tint(SummitStyle.ice)
                        Text("Checking photo offline…")
                            .font(.headline)
                    }
                    .padding(.horizontal, 18)
                    .padding(.vertical, 16)
                    .instrumentPanel()
                    .accessibilityIdentifier("checkingPhoto")
                } else {
                    if let error {
                        Text(error)
                            .font(.footnote)
                            .multilineTextAlignment(.center)
                            .padding(12)
                            .instrumentPanel(radius: 12)
                    } else if !isReady {
                        ProgressView("Opening camera…")
                            .tint(.white)
                            .padding(12)
                            .instrumentPanel()
                    } else {
                        Text(usesFixture && !DemoSettings.film ? "Demo photo" : "Frame the terrain ahead")
                            .font(.system(.footnote, design: .monospaced))
                            .padding(.horizontal, 12)
                            .padding(.vertical, 8)
                            .instrumentPanel()
                    }
                    Button(action: takePhoto) {
                        Circle()
                            .strokeBorder(.white, lineWidth: 2)
                            .overlay(Circle().fill(.white).padding(6))
                            .frame(width: 72, height: 72)
                            .opacity(isReady ? 1 : 0.4)
                    }
                    .buttonStyle(.plain)
                    .disabled(!isReady)
                    .accessibilityLabel("Take photo")
                    .accessibilityIdentifier("takePhoto")
                }
            }
            .padding(.horizontal, 16)
            .padding(.top, 8)
            .padding(.bottom, 16)
        }
        .foregroundStyle(.white)
        .preferredColorScheme(.dark)
        .task {
            if usesFixture {
                isReady = fixture != nil
                if !isReady { error = CameraFailure.photo.localizedDescription }
                return
            }
            do {
                try await capture.start()
                try Task.checkCancellation()
                isReady = true
            } catch is CancellationError {
                capture.stop()
            } catch {
                self.error = AppCopy.approved(error.localizedDescription) ?? CameraFailure.unavailable.localizedDescription
            }
        }
        .onDisappear {
            captureTask?.cancel()
            capture.stop()
        }
    }

    private func takePhoto() {
        guard !isChecking else { return }
        isChecking = true
        error = nil
        captureTask = Task {
            do {
                let image: UIImage?
                if usesFixture { image = fixture }
                else { image = try await UIImage(data: capture.photoData()) }
                guard let image, let frame = Self.normalized(image).cgImage else { throw CameraFailure.photo }
                try Task.checkCancellation()
                frozen = image
                try await model.checkPhoto(frame)
                try Task.checkCancellation()
                dismiss()
            } catch is CancellationError {
            } catch {
                frozen = nil
                isChecking = false
                self.error = AppCopy.approved(error.localizedDescription) ?? CameraFailure.photo.localizedDescription
            }
        }
    }

    private static func normalized(_ image: UIImage) -> UIImage {
        let scale = min(1, 1600 / max(image.size.width, image.size.height))
        let size = CGSize(width: image.size.width * scale, height: image.size.height * scale)
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        return UIGraphicsImageRenderer(size: size, format: format).image { _ in
            image.draw(in: CGRect(origin: .zero, size: size))
        }
    }
}

private struct FramingGuides: Shape {
    func path(in rect: CGRect) -> Path {
        var path = Path()
        let length: CGFloat = 22
        for (x, y, dx, dy) in [
            (rect.minX, rect.minY, 1.0, 1.0), (rect.maxX, rect.minY, -1.0, 1.0),
            (rect.minX, rect.maxY, 1.0, -1.0), (rect.maxX, rect.maxY, -1.0, -1.0)
        ] {
            path.move(to: CGPoint(x: x, y: y + dy * length))
            path.addLine(to: CGPoint(x: x, y: y))
            path.addLine(to: CGPoint(x: x + dx * length, y: y))
        }
        return path
    }
}

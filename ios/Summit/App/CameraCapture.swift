@preconcurrency import AVFoundation
import SwiftUI

enum CameraFailure: LocalizedError {
    case permission, unavailable, photo

    var errorDescription: String? {
        switch self {
        case .permission: "Allow camera access in Settings to take a terrain photo."
        case .unavailable: "The rear camera is unavailable."
        case .photo: "The photo could not be captured. Try again."
        }
    }
}

final class CameraCapture: @unchecked Sendable {
    let session = AVCaptureSession()
    private let queue = DispatchQueue(label: "app.summit.camera")
    private let output = AVCapturePhotoOutput()
    // The queue owns configuration and keeps the delegate alive for the capture.
    private var configured = false
    private var delegate: PhotoDelegate?

    func start() async throws {
        let granted = await AVCaptureDevice.requestAccess(for: .video)
        guard granted else { throw CameraFailure.permission }
        try Task.checkCancellation()
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, any Error>) in
            queue.async {
                do {
                    if !self.configured { try self.configure() }
                    if !self.session.isRunning { self.session.startRunning() }
                    continuation.resume()
                } catch {
                    continuation.resume(throwing: error)
                }
            }
        }
    }

    func stop() {
        queue.async {
            if self.session.isRunning { self.session.stopRunning() }
        }
    }

    func photoData() async throws -> Data {
        try await withCheckedThrowingContinuation { continuation in
            queue.async {
                guard self.session.isRunning, self.delegate == nil else {
                    continuation.resume(throwing: CameraFailure.unavailable)
                    return
                }
                let settings = AVCapturePhotoSettings()
                settings.photoQualityPrioritization = .balanced
                if let connection = self.output.connection(with: .video),
                   connection.isVideoRotationAngleSupported(90) {
                    connection.videoRotationAngle = 90
                }
                let delegate = PhotoDelegate { result in
                    self.queue.async {
                        self.delegate = nil
                        continuation.resume(with: result)
                    }
                }
                self.delegate = delegate
                self.output.capturePhoto(with: settings, delegate: delegate)
            }
        }
    }

    private func configure() throws {
        guard let device = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .back) else {
            throw CameraFailure.unavailable
        }
        let input = try AVCaptureDeviceInput(device: device)
        session.beginConfiguration()
        defer { session.commitConfiguration() }
        session.sessionPreset = .photo
        guard session.canAddInput(input), session.canAddOutput(output) else { throw CameraFailure.unavailable }
        session.addInput(input)
        session.addOutput(output)
        output.maxPhotoQualityPrioritization = .balanced
        configured = true
    }
}

private final class PhotoDelegate: NSObject, AVCapturePhotoCaptureDelegate, @unchecked Sendable {
    private var result: Result<Data, any Error> = .failure(CameraFailure.photo)
    private let completion: @Sendable (Result<Data, any Error>) -> Void

    init(completion: @escaping @Sendable (Result<Data, any Error>) -> Void) {
        self.completion = completion
    }

    func photoOutput(
        _ output: AVCapturePhotoOutput,
        didFinishProcessingPhoto photo: AVCapturePhoto,
        error: (any Error)?
    ) {
        if let error { result = .failure(error) }
        else if let data = photo.fileDataRepresentation() { result = .success(data) }
    }

    func photoOutput(
        _ output: AVCapturePhotoOutput,
        didFinishCaptureFor resolvedSettings: AVCaptureResolvedPhotoSettings,
        error: (any Error)?
    ) {
        completion(error.map { .failure($0) } ?? result)
    }
}

struct LiveCameraPreview: UIViewRepresentable {
    let capture: CameraCapture

    func makeUIView(context: Context) -> PreviewView {
        let view = PreviewView()
        view.preview.session = capture.session
        view.preview.videoGravity = .resizeAspectFill
        return view
    }

    func updateUIView(_ uiView: PreviewView, context: Context) { uiView.rotatePreview() }

    final class PreviewView: UIView {
        override class var layerClass: AnyClass { AVCaptureVideoPreviewLayer.self }
        var preview: AVCaptureVideoPreviewLayer { layer as! AVCaptureVideoPreviewLayer }

        override func layoutSubviews() {
            super.layoutSubviews()
            rotatePreview()
        }

        func rotatePreview() {
            guard let connection = preview.connection, connection.isVideoRotationAngleSupported(90),
                  connection.videoRotationAngle != 90 else { return }
            connection.videoRotationAngle = 90
        }
    }
}

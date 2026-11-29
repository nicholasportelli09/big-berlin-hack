// A picture from Photos or from Files instead of the camera. It goes to the same hazard check as a photo taken
// here. Both pickers are the system's own: they need no permission and no signal, and nothing leaves the phone.

import ImageIO
import PhotosUI
import SwiftUI
import UniformTypeIdentifiers

/// Two round glass buttons on the right edge of the camera screen: Photos above, Files below.
struct PhotoUploadRail: View {
    /// Called with the chosen picture.
    let picked: (UIImage) -> Void

    @State private var item: PhotosPickerItem?
    @State private var filesOpen = false
    @State private var failed = false

    var body: some View {
        VStack(spacing: 10) {
            PhotosPicker(selection: $item, matching: .images) { symbol("photo.on.rectangle") }
                .buttonStyle(.plain)
                .glass(.button, in: Circle())
                .accessibilityLabel("Choose a picture from Photos")

            Button { filesOpen = true } label: { symbol("folder") }
                .buttonStyle(.plain)
                .glass(.button, in: Circle())
                .accessibilityLabel("Choose a picture from Files")
        }
        .onChange(of: item) { _, chosen in
            guard let chosen else { return }
            item = nil
            Task {
                let data = try? await chosen.loadTransferable(type: Data.self)
                await MainActor.run { use(data) }
            }
        }
        .fileImporter(isPresented: $filesOpen, allowedContentTypes: [.image]) { result in
            guard case .success(let url) = result else {
                failed = true
                return
            }
            let scoped = url.startAccessingSecurityScopedResource()
            defer { if scoped { url.stopAccessingSecurityScopedResource() } }
            use(try? Data(contentsOf: url))
        }
        .alert("Summit could not read that picture", isPresented: $failed) {
            Button("OK", role: .cancel) {}
        } message: {
            Text("It may not be stored on this phone. Choose another one or take a photo.")
        }
    }

    private func symbol(_ name: String) -> some View {
        Image(systemName: name)
            .font(.system(size: 20, weight: .light))
            .foregroundStyle(Color.white)
            .frame(width: Brand.tap, height: Brand.tap)
            .contentShape(Circle())
    }

    private func use(_ data: Data?) {
        if let data, let image = Self.image(from: data) { picked(image) } else { failed = true }
    }

    /// Decodes the picture upright and no larger than a camera photo needs to be, so a 48 megapixel original does
    /// not fill the memory the models need.
    static func image(from data: Data, maxSide: Int = 2560) -> UIImage? {
        guard let source = CGImageSourceCreateWithData(data as CFData, nil) else { return nil }
        let options: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceThumbnailMaxPixelSize: maxSide,
        ]
        guard let scaled = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary) else { return nil }
        return UIImage(cgImage: scaled)
    }
}

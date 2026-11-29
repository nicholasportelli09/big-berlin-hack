// Camera hazard check: take a photo of the ground ahead; the vision models on the phone answer with one
// assess_hazards call. A picture from Photos or Files goes the same way (PhotoUpload.swift). The answer always says
// "possible" and tells the user to check it themselves.

import SwiftUI
import UIKit

struct CameraCheckView: View {
    @EnvironmentObject var state: AppState
    @Environment(\.dismiss) private var dismiss

    private var hasCamera: Bool { UIImagePickerController.isSourceTypeAvailable(.camera) }

    var body: some View {
        ZStack {
            Color.black.ignoresSafeArea()

            if let photo = state.photo {
                fill(photo)
            } else if hasCamera {
                CameraPicker(shutter: { state.shutter = $0 }) { image in
                    state.shutter = nil
                    if let image { state.assess(photo: image) } else { dismiss() }
                }
                .ignoresSafeArea()
            } else if let sample = Self.sample {
                // No camera (the Simulator): the bundled sample photo stands in.
                fill(sample)
            }

            // A picture from Photos or Files instead of the camera: the same check, on this phone. On the right edge
            // at mid height, where neither the system camera nor this screen has a control.
            if state.photo == nil && !state.assessing {
                PhotoUploadRail { image in
                    state.shutter = nil
                    state.assess(photo: image)
                }
                .padding(.trailing, Brand.margin)
                .frame(maxWidth: .infinity, alignment: .trailing)
            }

            LinearGradient(colors: [.black.opacity(0.55), .clear, .clear, .black.opacity(0.75)], startPoint: .top, endPoint: .bottom)
                .ignoresSafeArea()
                .allowsHitTesting(false)

            // Demo only (Settings > Summit > Demo position): a stored photo instead of the camera, checked by the same
            // models on this phone.
            if hasCamera && state.photo == nil && DemoPosition.enabled {
                VStack {
                    HStack {
                        Spacer()
                        Button { state.assess(photo: Self.demoPhoto.image) } label: {
                            Label("Sample photo", systemImage: "photo")
                                .font(Brand.sans(14, .medium)).foregroundStyle(.white)
                                .padding(.horizontal, 16).frame(height: Brand.tap)
                        }
                        .buttonStyle(.plain)
                        .glass(.button, in: Capsule())
                        .accessibilityHint("Checks a stored demo photo instead of the camera")
                    }
                    Spacer()
                }
                .padding(.horizontal, Brand.margin)
                .padding(.top, 64)
            }

            if state.photo != nil || !hasCamera {
                VStack(spacing: 14) {
                    HStack {
                        Button { dismiss() } label: {
                            Label("Map", systemImage: "chevron.left")
                                .font(Brand.sans(15, .medium)).foregroundStyle(.white)
                                .padding(.horizontal, 18).frame(height: Brand.tap)
                        }
                        .buttonStyle(.plain)
                        .glass(.button, in: Capsule())
                        Spacer()
                        if state.photo == nil && !hasCamera {
                            Text("Sample photo: Thomas Guthruf, CC BY-SA 4.0").font(Brand.sans(10.5)).foregroundStyle(.white.opacity(0.8))
                                .multilineTextAlignment(.trailing).frame(maxWidth: 150, alignment: .trailing)
                        } else if let photo = state.photo, photo === Self.demoPhoto.image {
                            Text("Sample photo: \(Self.demoPhoto.credit)").font(Brand.sans(10.5)).foregroundStyle(.white.opacity(0.8))
                                .multilineTextAlignment(.trailing).frame(maxWidth: 170, alignment: .trailing)
                        }
                    }
                    HStack {
                        Spacer()
                        ScreenTalkButton(hint: "")
                    }
                    Spacer()
                    if let hazard = state.hazard {
                        HazardCard(hazard: hazard) {
                            state.photo = nil
                            state.hazard = nil
                        } onMap: {
                            dismiss()
                        }
                    } else if state.assessing {
                        AssessProgress()
                            .padding(.bottom, 40)
                    } else {
                        Text("Point at the ground ahead, then take the photo.\nChecked on this phone, no signal needed.")
                            .font(Brand.sans(14)).foregroundStyle(.white).multilineTextAlignment(.center)
                        Button { state.assess(photo: Self.sample) } label: {
                            Circle().fill(Color.white.opacity(0.92)).frame(width: 68, height: 68)
                                .overlay(Circle().stroke(Color.white, lineWidth: 2).padding(-6))
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel("Take the photo")
                        .padding(.bottom, 16)
                    }
                }
                .padding(.horizontal, Brand.margin)
                .padding(.top, 8)
            }
            if state.isScripted {
                VStack {
                    Text("Scripted demo · no on-device models")
                        .font(Brand.sans(12, .medium)).foregroundStyle(.white)
                        .padding(.horizontal, 12).padding(.vertical, 6)
                        .background(Capsule().fill(Color.black.opacity(0.65)))
                    Spacer()
                }
                .padding(.top, 2)
                .allowsHitTesting(false)
            }
        }
    }

    /// A photo that fills the screen without widening the layout around it.
    private func fill(_ image: UIImage) -> some View {
        Color.black
            .overlay(Image(uiImage: image).resizable().scaledToFill())
            .clipped()
            .ignoresSafeArea()
    }

    /// The demo's stored photo: `demo-photo.jpg` and its credit line `demo-photo-credit.txt` in the app, else the
    /// map page's sample.
    static let demoPhoto: (image: UIImage?, credit: String) = {
        if let url = Bundle.main.url(forResource: "demo-photo", withExtension: "jpg"), let image = UIImage(contentsOfFile: url.path) {
            let credit = Bundle.main.url(forResource: "demo-photo-credit", withExtension: "txt")
                .flatMap { try? String(contentsOf: $0, encoding: .utf8) }?
                .trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            return (image, credit)
        }
        return (sample, "Thomas Guthruf, CC BY-SA 4.0")
    }()

    static let sample: UIImage? = {
        guard let url = Bundle.main.resourceURL?.appendingPathComponent("web/img/sample-crevasse.jpg") else { return nil }
        return UIImage(contentsOfFile: url.path)
    }()
}

struct HazardCard: View {
    let hazard: HazardPayload
    let again: () -> Void
    let onMap: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 6) {
                if !hazard.none { Image(systemName: "exclamationmark.triangle").font(.system(size: 12, weight: .medium)) }
                Text(badge).font(Brand.sans(11, .semibold)).tracking(1.3)
            }
            .foregroundStyle(hazard.level == "avoid" || hazard.none ? Color.white : Color(hex: 0x1A1205))
            .padding(.horizontal, 10).frame(height: 28)
            .background(Capsule().fill(hazard.none ? Color(hex: 0x3A4651) : (hazard.level == "avoid" ? Brand.sos : Brand.warn)))

            Text(hazard.title).font(Brand.sans(24, .light)).foregroundStyle(Brand.ink)
            Text((hazard.action.map { "\($0). " } ?? "") + "The camera can miss things. Check it yourself.")
                .font(Brand.sans(15)).foregroundStyle(Brand.ink2)
            if let place = hazard.rerouted {
                Text("Marked on the map. A possible line around it to \(place) is traced.").font(Brand.sans(15)).foregroundStyle(Brand.ink2)
            } else if !hazard.none {
                Text("Marked on the map ahead of you.").font(Brand.sans(15)).foregroundStyle(Brand.ink2)
            }
            HStack(spacing: 10) {
                button("Check again", primary: false, action: again)
                button("Show on map", primary: true, action: onMap)
            }
            .padding(.top, 4)
        }
        .padding(18)
        .frame(maxWidth: .infinity, alignment: .leading)
        .glass(.strong, in: RoundedRectangle(cornerRadius: Brand.radiusL, style: .continuous))
        .padding(.bottom, 12)
    }

    private var badge: String {
        if hazard.none { return "NONE SEEN" }
        return hazard.level.replacingOccurrences(of: "_", with: " ").uppercased()
    }

    private func button(_ title: String, primary: Bool, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(title).font(Brand.sans(15, .medium))
                .foregroundStyle(primary ? Brand.orangeInk : Brand.ink)
                .frame(maxWidth: .infinity).frame(height: Brand.tap)
                .overlay(RoundedRectangle(cornerRadius: Brand.radiusM, style: .continuous).stroke(primary ? Brand.orange : Brand.ink.opacity(0.22), lineWidth: 1))
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}

/// The system camera. Returns the photo, or nil if the user cancelled.
struct CameraPicker: UIViewControllerRepresentable {
    /// Hands out a way to press the shutter, so "take the photo" can be said.
    var shutter: ((@escaping () -> Void) -> Void)?
    let done: (UIImage?) -> Void

    func makeCoordinator() -> Coordinator { Coordinator(done: done) }

    func makeUIViewController(context: Context) -> UIImagePickerController {
        let picker = UIImagePickerController()
        picker.sourceType = .camera
        picker.delegate = context.coordinator
        shutter?({ [weak picker] in picker?.takePicture() })
        return picker
    }

    func updateUIViewController(_ controller: UIImagePickerController, context: Context) {}

    final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let done: (UIImage?) -> Void
        init(done: @escaping (UIImage?) -> Void) { self.done = done }

        func imagePickerController(_ picker: UIImagePickerController, didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            done(info[.originalImage] as? UIImage)
        }

        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) {
            done(nil)
        }
    }
}

/// While the photo is checked: which of the two steps runs, and the seconds so far, so a ~10 s check never looks
/// frozen. Step 2 starts when the backend says so (SummitPipeline.assess onStep), not on a timer.
struct AssessProgress: View {
    @EnvironmentObject var state: AppState

    var body: some View {
        VStack(spacing: 8) {
            HStack(spacing: 10) {
                ProgressView().tint(.white)
                Text(state.assessStep == 1 ? "Looking at the photo…" : "Deciding what to do…")
                    .font(Brand.sans(15)).foregroundStyle(.white)
            }
            TimelineView(.periodic(from: state.assessStarted, by: 1)) { context in
                let seconds = max(0, Int(context.date.timeIntervalSince(state.assessStarted)))
                Text("Step \(state.assessStep) of 2 · \(seconds) s · on this phone")
                    .font(Brand.mono(11)).foregroundStyle(.white.opacity(0.7))
            }
        }
        .accessibilityElement(children: .combine)
    }
}

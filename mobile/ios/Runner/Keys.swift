import AVFoundation
import CryptoKit
import Flutter
import ImageIO
import LocalAuthentication
import PhotosUI
import Security
import UIKit

/// The iPhone's half of lib/keys.dart, the same calls as android/.../MainActivity.kt.
/// The two signing keys for each server are made in the Secure Enclave and cannot be read out, by this app or any other.
/// LIST asks what is waiting and needs no prompt. APPROVAL signs answers and needs Face ID, Touch ID or the passcode.
/// On Android the key itself allows 20 seconds after that; here the Secure Enclave asks each time, and `recent` reuses the answer it got for at most 20 seconds.
final class Keys: NSObject {
  static let shared = Keys()
  private var channel: FlutterMethodChannel?
  private var code: String?
  private var scanned: [String: String]?
  private var photo: FlutterResult?
  private var confirmed: (context: LAContext, at: TimeInterval)?

  func attach(_ messenger: FlutterBinaryMessenger) {
    channel = FlutterMethodChannel(name: "laris/keys", binaryMessenger: messenger)
    channel?.setMethodCallHandler { [weak self] call, result in self?.handle(call, result) }
  }

  // MARK: links from the website

  func full(_ s: String, _ rule: String) -> Bool { s.range(of: "^(?:\(rule))\\z", options: .regularExpression) != nil }

  /// my.laris.app://connected?code=... and my.laris.app://scan?at=https://...&s=... Another app could claim the same scheme; the code is only good for this phone's key.
  func open(_ url: URL) {
    guard url.scheme == "my.laris.app", let parts = URLComponents(url: url, resolvingAgainstBaseURL: false) else { return }
    var q: [String: String] = [:]
    for i in parts.queryItems ?? [] where q[i.name] == nil { q[i.name] = i.value }
    if url.host == "scan" {
      let rules = ["at": "https?://[A-Za-z0-9.:-]{1,253}", "s": "[A-Za-z0-9_-]{22}", "p": "[0-9]{9}", "l": "[A-Za-z0-9_-]{20,64}"]
      scanned = q.filter { k, v in rules[k].map { full(v, $0) } ?? false }
    } else if url.host == "connected", let c = q["code"], full(c, "[A-Za-z0-9_-]{43}") {
      code = c
    } else { return }
    channel?.invokeMethod("link", arguments: nil)
  }

  // MARK: calls from Dart

  private func handle(_ call: FlutterMethodCall, _ result: @escaping FlutterResult) {
    let a = call.arguments as? [String: Any] ?? [:]
    let server = a["server"] as? String ?? ""
    switch call.method {
    case "publicKeys":
      answer(result) {
        let list = try self.publicKey(self.name("list", server), false), approval = try self.publicKey(self.name("approval", server), true)
        return ["list": list.base64EncodedString(), "approval": approval.base64EncodedString(), "thumb": self.hex(list)]
      }
    case "sign":
      guard let message = a["message"] as? String else { return result(FlutterError(code: "args", message: "no message", details: nil)) }
      if a["approval"] as? Bool != true { return answer(result) { try self.sign(self.name("list", server), message, false, nil) } }
      confirm(a["subtitle"] as? String ?? "LARIS", recent: a["recent"] as? Bool == true) { context, failed in
        guard let context else { return result(FlutterError(code: failed, message: nil, details: nil)) }
        self.answer(result) { try self.sign(self.name("approval", server), message, true, context) }
      }
    case "reset":
      for kind in ["list", "approval"] { SecItemDelete(query(name(kind, server)) as CFDictionary) }
      result(nil)
    case "phone": result(["name": UIDevice.current.name, "model": model(), "id": phoneId()])
    case "safety": result(broken() ? "rooted" : "")
    case "open":
      guard let s = a["url"] as? String, let url = URL(string: s) else { return result(FlutterError(code: "args", message: nil, details: nil)) }
      UIApplication.shared.open(url)
      result(nil)
    case "takeLink": result(code); code = nil
    case "takeScan": result(scanned); scanned = nil
    case "scan": scan(result)
    case "camera":  // no address opens the Camera app; this is where a refused camera is allowed again
      if let url = URL(string: UIApplication.openSettingsURLString) { UIApplication.shared.open(url) }
      result(nil)
    case "photo": pick(camera: a["camera"] as? Bool == true, result)
    default: result(FlutterMethodNotImplemented)
    }
  }

  private func answer(_ result: @escaping FlutterResult, _ work: () throws -> Any) {
    do { result(try work()) } catch { result(FlutterError(code: "key", message: String((error as NSError).code), details: nil)) }
  }

  // MARK: keys

  /// Every server gets keys of its own: with shared ones, a dishonest server could have the person sign something meant for another.
  private func name(_ kind: String, _ server: String) -> String { "laris_\(kind)_key" + (server.isEmpty ? "" : "_" + hex(Data(server.utf8))) }
  private func hex(_ d: Data) -> String { SHA256.hash(data: d).map { String(format: "%02x", $0) }.joined() }

  private func query(_ name: String) -> [String: Any] {
    [kSecClass as String: kSecClassKey, kSecAttrApplicationTag as String: Data(name.utf8), kSecAttrKeyType as String: kSecAttrKeyTypeECSECPrimeRandom]
  }

  private func key(_ name: String, _ person: Bool, _ context: LAContext?) throws -> SecKey {
    var q = query(name)
    q[kSecReturnRef as String] = true
    if let context { q[kSecUseAuthenticationContext as String] = context }
    var found: CFTypeRef?
    let status = SecItemCopyMatching(q as CFDictionary, &found)
    if status == errSecSuccess, let found { return found as! SecKey }  // the query asks for keys only
    guard status == errSecItemNotFound else { throw NSError(domain: NSOSStatusErrorDomain, code: Int(status)) }
    var error: Unmanaged<CFError>?
    // the approval key needs a passcode on the phone, and goes when the passcode is taken off
    guard let access = SecAccessControlCreateWithFlags(nil, person ? kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly : kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly,
                                                       person ? [.privateKeyUsage, .userPresence] : .privateKeyUsage, &error),
      let made = SecKeyCreateRandomKey([
        kSecAttrKeyType as String: kSecAttrKeyTypeECSECPrimeRandom, kSecAttrKeySizeInBits as String: 256, kSecAttrTokenID as String: kSecAttrTokenIDSecureEnclave,
        kSecPrivateKeyAttrs as String: [kSecAttrIsPermanent as String: true, kSecAttrApplicationTag as String: Data(name.utf8), kSecAttrAccessControl as String: access] as [String: Any],
      ] as [String: Any] as CFDictionary, &error)
    else { throw error!.takeRetainedValue() as Error }
    return made
  }

  /// As X.509, which is what the server reads (src/api/app_auth.py): the fixed start of a P-256 key, then the point Apple gives.
  func publicKey(_ name: String, _ person: Bool) throws -> Data {
    var error: Unmanaged<CFError>?
    guard let open = SecKeyCopyPublicKey(try key(name, person, nil)), let point = SecKeyCopyExternalRepresentation(open, &error) as Data?, point.count == 65
    else { throw NSError(domain: "laris", code: 1) }
    return Data([0x30, 0x59, 0x30, 0x13, 0x06, 0x07, 0x2a, 0x86, 0x48, 0xce, 0x3d, 0x02, 0x01, 0x06, 0x08, 0x2a, 0x86, 0x48, 0xce, 0x3d, 0x03, 0x01, 0x07, 0x03, 0x42, 0x00]) + point
  }

  func sign(_ name: String, _ message: String, _ person: Bool, _ context: LAContext?) throws -> String {
    var error: Unmanaged<CFError>?
    guard let s = SecKeyCreateSignature(try key(name, person, context), .ecdsaSignatureMessageX962SHA256, Data(message.utf8) as CFData, &error) as Data?
    else { throw error!.takeRetainedValue() as Error }
    return s.base64EncodedString()
  }

  /// Face ID, Touch ID or the passcode. `systemUptime` and not the clock, which a person can set back.
  private func confirm(_ why: String, recent: Bool, _ done: @escaping (LAContext?, String) -> Void) {
    if recent, let c = confirmed, ProcessInfo.processInfo.systemUptime - c.at < 20 { return done(c.context, "") }
    confirmed?.context.invalidate()
    confirmed = nil
    let context = LAContext()
    context.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: why.isEmpty ? "LARIS" : why) { ok, error in
      DispatchQueue.main.async {
        if ok { self.confirmed = (context, ProcessInfo.processInfo.systemUptime); return done(context, "") }
        let c = (error as? LAError)?.code
        done(nil, c == .userCancel || c == .systemCancel || c == .appCancel ? "cancelled" : "unavailable")
      }
    }
  }

  /// Leaving the app ends the 20 seconds.
  func away() { confirmed?.context.invalidate(); confirmed = nil }

  // MARK: about this phone

  /// "iPhone17,1, iOS 26.2", in plain ASCII because it travels in a header.
  private func model() -> String {
    var info = utsname()
    uname(&info)
    let machine = withUnsafeBytes(of: &info.machine) { String(decoding: $0.prefix { $0 != 0 }, as: UTF8.self) }
    return String("\(machine), iOS \(UIDevice.current.systemVersion)".filter { $0.isASCII && $0 != "(" && $0 != ")" }.prefix(100))
  }

  /// A random number kept in the Keychain, which outlives uninstalling: the same phone is not listed twice.
  private func phoneId() -> String {
    let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "my.laris.app", kSecAttrAccount as String: "phone"]
    var found: CFTypeRef?
    if SecItemCopyMatching(q.merging([kSecReturnData as String: true]) { $1 } as CFDictionary, &found) == errSecSuccess, let d = found as? Data { return hex(d) }
    let d = Data(UUID().uuidString.utf8)
    let ok = SecItemAdd(q.merging([kSecValueData as String: d, kSecAttrAccessible as String: kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly]) { $1 } as CFDictionary, nil)
    return ok == errSecSuccess ? hex(d) : ""
  }

  /// ponytail: finds an ordinary jailbreak by its files. One that hides itself is not found; that needs Apple's App Attest, checked on the server.
  private func broken() -> Bool {
    #if targetEnvironment(simulator)
      return false
    #else
      return ["/Applications/Cydia.app", "/Applications/Sileo.app", "/var/jb", "/usr/sbin/sshd", "/bin/bash", "/etc/apt", "/Library/MobileSubstrate/MobileSubstrate.dylib"]
        .contains { FileManager.default.fileExists(atPath: $0) }
    #endif
  }

  // MARK: camera and photos

  private var top: UIViewController? {
    var c = UIApplication.shared.connectedScenes.compactMap { ($0 as? UIWindowScene)?.windows.first { $0.isKeyWindow } }.first?.rootViewController
    while let over = c?.presentedViewController { c = over }
    return c
  }

  private func scan(_ result: @escaping FlutterResult) {
    AVCaptureDevice.requestAccess(for: .video) { ok in
      DispatchQueue.main.async {
        guard ok, let page = ScanController(result), let top = self.top else { return result(FlutterError(code: "none", message: nil, details: nil)) }
        top.present(page, animated: true)
      }
    }
  }

  private func pick(camera: Bool, _ result: @escaping FlutterResult) {
    photo?(nil)
    photo = nil
    guard let top else { return result(nil) }
    if camera {
      guard UIImagePickerController.isSourceTypeAvailable(.camera) else { return result(FlutterError(code: "photo", message: "no camera", details: nil)) }
      let c = UIImagePickerController()
      c.sourceType = .camera
      c.delegate = self
      c.modalPresentationStyle = .fullScreen  // a card could be swiped away without an answer
      photo = result
      top.present(c, animated: true)
    } else {
      var set = PHPickerConfiguration()  // Apple's own picker: LARIS sees the one photo that was chosen and needs no permission for the rest
      set.filter = .images
      let c = PHPickerViewController(configuration: set)
      c.delegate = self
      c.presentationController?.delegate = self
      photo = result
      top.present(c, animated: true)
    }
  }

  /// At most 2000 pixels a side, as JPEG: readable, and small enough for a slow connection. Drawing it again turns it upright and drops the place it was taken.
  private func done(_ data: Data?) {
    let r = photo
    photo = nil
    guard let data else { r?(nil); return }
    DispatchQueue.global(qos: .userInitiated).async {
      var small: Data?
      if let source = CGImageSourceCreateWithData(data as CFData, nil),
        let image = CGImageSourceCreateThumbnailAtIndex(source, 0, [kCGImageSourceCreateThumbnailFromImageAlways: true, kCGImageSourceCreateThumbnailWithTransform: true, kCGImageSourceThumbnailMaxPixelSize: 2000] as CFDictionary) {
        small = UIImage(cgImage: image).jpegData(compressionQuality: 0.85)
      }
      DispatchQueue.main.async { r?(small.map { FlutterStandardTypedData(bytes: $0) } ?? FlutterError(code: "photo", message: "unreadable", details: nil)) }
    }
  }
}

extension Keys: UIImagePickerControllerDelegate, UINavigationControllerDelegate, PHPickerViewControllerDelegate, UIAdaptivePresentationControllerDelegate {
  func imagePickerControllerDidCancel(_ picker: UIImagePickerController) { picker.dismiss(animated: true); done(nil) }
  func imagePickerController(_ picker: UIImagePickerController, didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
    picker.dismiss(animated: true)
    done((info[.originalImage] as? UIImage)?.jpegData(compressionQuality: 0.95))
  }
  func picker(_ picker: PHPickerViewController, didFinishPicking results: [PHPickerResult]) {
    picker.dismiss(animated: true)
    guard let one = results.first?.itemProvider else { return done(nil) }
    one.loadDataRepresentation(forTypeIdentifier: "public.image") { data, _ in DispatchQueue.main.async { self.done(data ?? Data()) } }  // empty: "unreadable"
  }
  func presentationControllerDidDismiss(_ controller: UIPresentationController) { done(nil) }  // swiped away
}

/// The camera with a Cancel button. Gives the text of the first QR code, or null when the person went back.
final class ScanController: UIViewController, AVCaptureMetadataOutputObjectsDelegate {
  private let session = AVCaptureSession()
  private let picture: AVCaptureVideoPreviewLayer
  private let turns = DispatchQueue(label: "laris.scan")
  private var result: FlutterResult?

  init?(_ result: @escaping FlutterResult) {
    picture = AVCaptureVideoPreviewLayer(session: session)
    super.init(nibName: nil, bundle: nil)
    let codes = AVCaptureMetadataOutput()
    guard let camera = AVCaptureDevice.default(for: .video), let input = try? AVCaptureDeviceInput(device: camera), session.canAddInput(input), session.canAddOutput(codes) else { return nil }
    session.addInput(input)
    session.addOutput(codes)
    guard codes.availableMetadataObjectTypes.contains(.qr) else { return nil }
    codes.metadataObjectTypes = [.qr]
    codes.setMetadataObjectsDelegate(self, queue: .main)
    self.result = result
    modalPresentationStyle = .fullScreen
  }
  required init?(coder: NSCoder) { nil }

  override func viewDidLoad() {
    super.viewDidLoad()
    view.backgroundColor = .black
    picture.videoGravity = .resizeAspectFill
    view.layer.addSublayer(picture)
    var look = UIButton.Configuration.filled()
    look.title = Bundle(for: UIButton.self).localizedString(forKey: "Cancel", value: "Cancel", table: nil)  // in the phone's language
    look.baseBackgroundColor = .white
    look.baseForegroundColor = .black
    look.buttonSize = .large
    let back = UIButton(configuration: look, primaryAction: UIAction { [weak self] _ in self?.finish(nil) })
    back.translatesAutoresizingMaskIntoConstraints = false
    view.addSubview(back)
    NSLayoutConstraint.activate([
      back.centerXAnchor.constraint(equalTo: view.centerXAnchor), back.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.bottomAnchor, constant: -24),
      back.heightAnchor.constraint(greaterThanOrEqualToConstant: 48),
    ])
    turns.async { self.session.startRunning() }
  }
  override func viewDidLayoutSubviews() { super.viewDidLayoutSubviews(); picture.frame = view.bounds }

  func metadataOutput(_ output: AVCaptureMetadataOutput, didOutput objects: [AVMetadataObject], from connection: AVCaptureConnection) {
    if let text = objects.lazy.compactMap({ ($0 as? AVMetadataMachineReadableCodeObject)?.stringValue }).first { finish(text) }
  }

  private func finish(_ text: String?) {
    guard let r = result else { return }
    result = nil
    turns.async { self.session.stopRunning() }
    dismiss(animated: true) { r(text) }
  }
}

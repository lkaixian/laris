import Flutter
import UIKit

class SceneDelegate: FlutterSceneDelegate {
  private var cover: UIView?

  override func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options: UIScene.ConnectionOptions) {
    super.scene(scene, willConnectTo: session, options: options)
    options.urlContexts.forEach { Keys.shared.open($0.url) }  // opened by a link
  }

  override func scene(_ scene: UIScene, openURLContexts contexts: Set<UIOpenURLContext>) {
    super.scene(scene, openURLContexts: contexts)
    contexts.forEach { Keys.shared.open($0.url) }
  }

  /// No business figures in the list of recent apps.
  override func sceneDidEnterBackground(_ scene: UIScene) {
    super.sceneDidEnterBackground(scene)
    Keys.shared.away()
    guard let window, cover == nil else { return }
    let c = UIView(frame: window.bounds)
    c.autoresizingMask = [.flexibleWidth, .flexibleHeight]
    c.backgroundColor = UIColor(red: 0, green: 0x56 / 255, blue: 0x3F / 255, alpha: 1)
    window.addSubview(c)
    cover = c
  }

  override func sceneWillEnterForeground(_ scene: UIScene) {
    super.sceneWillEnterForeground(scene)
    cover?.removeFromSuperview()
    cover = nil
  }
}

import 'package:flutter/services.dart';

/// The two keys of this phone live in the Android Keystore (android/.../MainActivity.kt); the private halves never reach this code.
/// Each server has a pair of its own, so what is signed for one is worth nothing at another. The list key signs without a prompt. The approval key needs a fingerprint or the screen lock each time it signs.
class PhoneKeys {
  static const _ch = MethodChannel('laris/keys');

  /// The server whose keys were made before keys had a server in their name (lib/accounts.dart).
  static String firstServer = '';
  static String _tag(String server) => server == firstServer ? '' : server;

  /// `thumb` is the SHA-256 of the list key, which the website ties its one-time code to.
  static Future<({String list, String approval, String thumb})> publicKeys(String server) async {
    final m = await _ch.invokeMapMethod<String, String>('publicKeys', {'server': _tag(server)});
    return (list: m!['list']!, approval: m['approval']!, thumb: m['thumb']!);
  }

  static Future<String> signList(String server, String message) async => (await _ch.invokeMethod<String>('sign', {'server': _tag(server), 'message': message, 'approval': false}))!;

  /// Shows the fingerprint or screen lock prompt, then signs. Throws a PlatformException with code `cancelled` if the person backs out.
  /// `recent`: no second prompt within the 20 seconds the last one is good for. Never used to approve a sign-in.
  static Future<String> signApproval(String server, String message, {required String title, required String subtitle, bool recent = false}) async =>
      (await _ch.invokeMethod<String>('sign', {'server': _tag(server), 'message': message, 'approval': true, 'title': title, 'subtitle': subtitle, 'recent': recent}))!;

  /// The name the person gave this phone in Android's settings, what it is ("Samsung SM-S911B, Android 16"), and a hash that stays the same
  /// when the app is installed again.
  static Future<({String name, String model, String id})> phone() async {
    final m = await _ch.invokeMapMethod<String, String>('phone');
    return (name: m!['name']!, model: m['model']!, id: m['id'] ?? '');
  }

  /// 'rooted', 'developer' (developer options are on) or '' (lib/safety.dart).
  static Future<String> safety() async => await _ch.invokeMethod<String>('safety') ?? '';

  /// Opens a page in the phone's browser.
  static Future<void> open(String url) => _ch.invokeMethod('open', {'url': url});

  /// A photo from the camera or the gallery, made smaller, as JPEG. Null when the person went back.
  static Future<Uint8List?> photo({required bool camera}) => _ch.invokeMethod<Uint8List>('photo', {'camera': camera});

  /// The one-time code the website's Connect page handed over, once. `onLink` runs when one arrives while the app is open.
  static Future<String?> takeLink() => _ch.invokeMethod<String>('takeLink');
  /// What a QR code asked for, once: the server's address (at) and at most one of s (sign in), p (pairing code), l (another shop's link).
  static Future<Map<String, String>?> takeScan() async {
    final m = _read;
    _read = null;
    return m ?? await _ch.invokeMapMethod<String, String>('takeScan');
  }

  static Map<String, String>? _read;
  static void Function()? _onLink;
  static final _qr = RegExp(r'^(https?://[A-Za-z0-9.:-]{1,253})/#/(?:scan(?:\?(?:s=([\w-]{22})|p=(\d{9})))?|s/([\w-]{20,64}))$');

  /// Opens the scanner in the app. What the code asked for then arrives like one from the website: onLink, takeScan. False: not a QR code of LARIS.
  static Future<bool> scan() async {
    final text = await _ch.invokeMethod<String>('scan');
    if (text == null) return true; // the person went back
    final m = _qr.firstMatch(text.trim());
    if (m == null) return false;
    _read = {'at': m[1]!, 's': ?m[2], 'p': ?m[3], 'l': ?m[4]};
    _onLink?.call();
    return true;
  }

  /// Opens the phone's own camera app, which reads QR codes: for a phone without Google Play services.
  static Future<void> camera() => _ch.invokeMethod('camera');
  static void onLink(void Function() f) {
    _onLink = f;
    _ch.setMethodCallHandler((c) async { if (c.method == 'link') f(); });
  }

  static Future<void> reset(String server) => _ch.invokeMethod('reset', {'server': _tag(server)});
}

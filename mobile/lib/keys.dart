import 'package:flutter/services.dart';

/// The two keys of this phone live in the Android Keystore (android/.../MainActivity.kt); the private halves never reach this code.
/// The list key signs without a prompt. The approval key needs a fingerprint or the screen lock each time it signs.
class PhoneKeys {
  static const _ch = MethodChannel('laris/keys');

  static Future<({String list, String approval})> publicKeys() async {
    final m = await _ch.invokeMapMethod<String, String>('publicKeys');
    return (list: m!['list']!, approval: m['approval']!);
  }

  static Future<String> signList(String message) async => (await _ch.invokeMethod<String>('sign', {'message': message, 'approval': false}))!;

  /// Shows the fingerprint or screen lock prompt, then signs. Throws a PlatformException with code `cancelled` if the person backs out.
  static Future<String> signApproval(String message, {required String title, required String subtitle}) async =>
      (await _ch.invokeMethod<String>('sign', {'message': message, 'approval': true, 'title': title, 'subtitle': subtitle}))!;

  /// The name the person gave this phone in Android's settings, and what it is ("Samsung SM-S911B, Android 16").
  static Future<({String name, String model})> phone() async {
    final m = await _ch.invokeMapMethod<String, String>('phone');
    return (name: m!['name']!, model: m['model']!);
  }

  static Future<void> reset() => _ch.invokeMethod('reset');
}

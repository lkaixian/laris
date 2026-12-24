import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import 'keys.dart';

class ApiError implements Exception {
  ApiError(this.code, this.message, [this.status = 0]);
  final String code, message;
  /// 0 = no answer at all.
  final int status;

  /// The service, not the request, is the problem: no answer, a proxy's 502/504 or bare 503, or LARIS's own 503 (database down).
  /// Same rules as the web and desktop apps and docs/API_ERRORS.md.
  bool get serviceDown => (status == 0 && (code == 'network' || code == 'timeout')) || status == 502 || status == 504 || (status == 503 && (code == 'error' || code == 'http_error'));
  bool get serviceUnavailable => status == 503 && !serviceDown;

  @override
  String toString() => message;
}

class Challenge {
  Challenge(this.id, this.ip, this.agent, this.seconds);
  final String id, ip, agent;
  final int seconds;
}

/// https only: a sign-in approval over plain http could be read and replayed on the way. A debug build may also use a server on this computer.
String? cleanServer(String input) {
  var s = input.trim();
  if (s.isEmpty) return null;
  if (!s.contains('://')) s = 'https://$s';
  final u = Uri.tryParse(s);
  if (kDebugMode && u != null && u.scheme == 'http' && u.host == 'localhost') return u.origin;
  if (u == null || u.scheme != 'https' || u.host.isEmpty || u.hasQuery || u.hasFragment || (u.path.isNotEmpty && u.path != '/')) return null;
  return 'https://${u.host}${u.hasPort ? ':${u.port}' : ''}';
}

class Api {
  Api(this.server, [this.deviceId]);
  final String server;
  final String? deviceId;

  /// Tells the server which phone this is, for the list under Account. A header, because older servers refuse unknown fields.
  static String agent = 'LARIS-Android';

  int get _ts => DateTime.now().millisecondsSinceEpoch ~/ 1000;

  Future<Map<String, dynamic>> _post(String path, Map<String, dynamic> body) =>
      _send(http.post(Uri.parse('$server$path'), headers: {'Content-Type': 'application/json', 'User-Agent': agent}, body: jsonEncode(body)));

  Future<Map<String, dynamic>> get(String path, String token) => _send(http.get(Uri.parse('$server$path'), headers: {'Authorization': 'Bearer $token', 'User-Agent': agent}));

  Future<Map<String, dynamic>> _send(Future<http.Response> request) async {
    final http.Response r;
    try {
      r = await request.timeout(const Duration(seconds: 15));
    } on TimeoutException {
      throw ApiError('timeout', 'The server took too long to answer.');
    } catch (_) {
      throw ApiError('network', 'Cannot reach the server.');
    }
    // a proxy's 502 or a maintenance page is HTML, not JSON: that must not crash the app
    Map<String, dynamic> data;
    try {
      final j = r.body.isEmpty ? null : jsonDecode(r.body);
      data = j is Map<String, dynamic> ? j : <String, dynamic>{};
    } catch (_) {
      data = <String, dynamic>{};
    }
    if (r.statusCode >= 200 && r.statusCode < 300) return data;
    final e = (data['error'] is Map<String, dynamic> ? data['error'] : <String, dynamic>{}) as Map<String, dynamic>;
    final code = '${e['code'] ?? 'error'}';
    // 5xx: never show server internals; a 503 with its own message (database) keeps it
    final own = e['message'] is String && (r.statusCode < 500 || (r.statusCode == 503 && code != 'error'));
    throw ApiError(code, own ? '${e['message']}' : (r.statusCode >= 500 ? 'Server error (${r.statusCode}).' : 'Request failed (${r.statusCode})'), r.statusCode);
  }

  /// Whether this server has the sign-in for this app: a server that has it answers 422 to an empty request, one of before it 404 or 405.
  Future<bool> canConnect() async {
    try {
      await _post('/api/app/session', {});
    } on ApiError catch (e) {
      if (e.status == 422) return true;
      if (e.status == 404 || e.status == 405) return false;
      rethrow;
    }
    return false;
  }

  /// Signs in with the fingerprint key and returns the session's token. Only for a phone connected on the website.
  Future<String> signIn({required String title, required String subtitle}) async => (await _signed('session', title, subtitle))['token'] as String;

  /// Takes this phone off the account, on the server too.
  Future<void> leave({required String title, required String subtitle}) => _signed('leave', title, subtitle);

  Future<Map<String, dynamic>> _signed(String what, String title, String subtitle) async {
    final ts = _ts;
    return _post('/api/app/$what', {'device_id': deviceId, 'ts': ts, 'sig': await PhoneKeys.signApproval('$what\n$deviceId\n$ts', title: title, subtitle: subtitle, recent: true)});
  }

  /// Pairs this phone: proves both keys belong to it, and returns the device id the server made.
  Future<String> pair(String code, String name, {required String title, required String subtitle}) async {
    final keys = await PhoneKeys.publicKeys();
    final ts = _ts;
    final data = await _post('/api/app/pair', {
      'code': code,
      'name': name,
      'public_key': keys.list,
      'approval_key': keys.approval,
      'ts': ts,
      'sig': await PhoneKeys.signList('pair\n$code\n$ts'),
      'approval_sig': await PhoneKeys.signApproval('pair-approval\n$code\n$ts', title: title, subtitle: subtitle),
    });
    return data['device_id'] as String;
  }

  /// Tells the server where to push ("a sign-in is waiting"). Signed with the listing key over the token itself.
  Future<void> registerPush(String token) async {
    final ts = _ts;
    await _post('/api/app/push-token', {'device_id': deviceId, 'token': token, 'ts': ts, 'sig': await PhoneKeys.signList('push\n$deviceId\n$token\n$ts')});
  }

  Future<List<Challenge>> waiting() async {
    final ts = _ts;
    final data = await _post('/api/app/challenges', {'device_id': deviceId, 'ts': ts, 'sig': await PhoneKeys.signList('list\n$deviceId\n$ts')});
    return (data['challenges'] as List)
        .map((c) => Challenge(c['id'] as String, '${c['ip'] ?? ''}', '${c['agent'] ?? ''}', (c['seconds'] as num).toInt()))
        .toList();
  }

  /// `choice` is the number the person typed; the server never sends it here. approve=false is the "it was not me" button.
  Future<bool> answer(String challenge, int choice, bool approve, {required String title, required String subtitle}) async {
    final ts = _ts;
    final sig = await PhoneKeys.signApproval('answer\n$challenge\n$choice\n$approve\n$ts', title: title, subtitle: subtitle);
    final data = await _post('/api/app/challenges/answer', {'device_id': deviceId, 'challenge_id': challenge, 'choice': choice, 'approve': approve, 'ts': ts, 'sig': sig});
    return data['status'] == 'approved';
  }
}

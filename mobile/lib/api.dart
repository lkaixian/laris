import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import 'keys.dart';
import 'main.dart' show tr;

class ApiError implements Exception {
  ApiError(this.code, this.message, [this.status = 0]);
  final String code, message;
  /// 0 = no answer at all.
  final int status;

  /// The service, not the request, is the problem: no answer, a proxy's 502/504 or bare 503, or LARIS's own 503 (database down).
  /// Same rules as the web and desktop apps and docs/API_ERRORS.md.
  bool get serviceDown => (status == 0 && (code == 'network' || code == 'timeout')) || status == 502 || status == 504 || (status == 503 && (code == 'error' || code == 'http_error'));
  bool get serviceUnavailable => code == 'db_unavailable'; // another 503 is one service (Telegram, the AI), not LARIS

  @override
  String toString() => message;
}

class Challenge {
  Challenge(this.id, this.ip, this.agent, this.seconds, {this.change = false});
  final String id, ip, agent;
  final int seconds;
  final bool change; // not a sign-in: a change to the account waits for "it is me"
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

  /// The same after the app is installed again, so the server replaces the old entry. Only sent with the phone's own signed requests.
  static String phone = '';

  int get _ts => DateTime.now().millisecondsSinceEpoch ~/ 1000;

  /// One connection kept open for all requests: a new one each time costs a DNS look-up and a TLS handshake.
  static http.Client Function() connect = http.Client.new; // tests put their own here
  static http.Client _line = connect();
  /// The next request opens a new one. Those under way on the old one still finish; it closes by itself once idle.
  static void redial() => _line = connect();

  /// Every request goes out here. An API never redirects: following one could carry a request, or bring an answer, from somewhere else.
  Future<http.Response> _go(http.BaseRequest q, [String? token]) async {
    q.followRedirects = false;
    q.headers.addAll({'User-Agent': agent, 'Accept-Language': tr('en', 'ms', 'zh', 'ta'), if (token != null) 'Authorization': 'Bearer $token'});
    return http.Response.fromStream(await _line.send(q));
  }

  http.Request _req(String method, String path, [Map<String, dynamic>? body]) {
    final q = http.Request(method, Uri.parse('$server$path'));
    if (phone.isNotEmpty && path.startsWith('/api/app/')) q.headers['X-Laris-Phone'] = phone;
    if (body != null) { q.headers['Content-Type'] = 'application/json'; q.body = jsonEncode(body); }
    return q;
  }

  Future<Map<String, dynamic>> _post(String path, Map<String, dynamic> body) => _send(_go(_req('POST', path, body)));

  Future<Map<String, dynamic>> get(String path, String token) => _send(_go(_req('GET', path), token));

  /// A picture that needs the sign-in.
  Future<Uint8List> picture(String path, String token) async {
    final http.Response r;
    try {
      r = await _go(_req('GET', path), token).timeout(const Duration(seconds: 20));
    } catch (_) {
      throw ApiError('network', 'Cannot reach the server.');
    }
    if (r.statusCode != 200) throw ApiError('error', 'Request failed (${r.statusCode})', r.statusCode);
    return r.bodyBytes;
  }

  Future<Map<String, dynamic>> post(String path, String token, Map<String, dynamic> body) =>
      _send(_go(_req('POST', path, body), token), 60); // drafting asks the AI

  Future<Map<String, dynamic>> upload(String path, String token, String field, Uint8List bytes) =>
      _send(_go(http.MultipartRequest('POST', Uri.parse('$server$path'))..files.add(http.MultipartFile.fromBytes(field, bytes, filename: 'photo.jpg')), token), 90);

  /// What the customer sees and signs: the link is the permission, so no session goes along.
  Future<Map<String, dynamic>> delivery(String link) => _send(_go(_req('GET', '/api/public/delivery/$link')));
  Future<Map<String, dynamic>> signDelivery(String link, Map<String, dynamic> body) => _post('/api/public/delivery/$link/sign', body);

  /// A list comes back as {'items': [...]}.
  Future<Map<String, dynamic>> _send(Future<http.Response> request, [int seconds = 15]) async {
    final http.Response r;
    try {
      r = await request.timeout(Duration(seconds: seconds));
    } on TimeoutException {
      redial(); // the network may have changed under it
      throw ApiError('timeout', 'The server took too long to answer.');
    } catch (_) {
      throw ApiError('network', 'Cannot reach the server.');
    }
    // a proxy's 502 or a maintenance page is HTML, not JSON: that must not crash the app
    Map<String, dynamic> data;
    try {
      final j = r.body.isEmpty ? null : jsonDecode(r.body);
      data = j is Map<String, dynamic> ? j : j is List ? {'items': j} : <String, dynamic>{};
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
    final sig = await PhoneKeys.signApproval(server, '$what\n$deviceId\n$ts', title: title, subtitle: subtitle, recent: true);
    if (_ts - ts > 50) throw ApiError('slow', tr('That took too long. Try again.', 'Itu mengambil masa terlalu lama. Cuba lagi.', '用时太久了，请再试一次。', 'அதிக நேரம் ஆனது. மீண்டும் முயலவும்.')); // the server would blame the phone's clock
    return _post('/api/app/$what', {'device_id': deviceId, 'ts': ts, 'sig': sig});
  }

  /// Pairs this phone: proves both keys belong to it, and returns the device id the server made, with who it is for (empty from an older server).
  Future<({String device, String name, String org})> pair(String code, String name, {required String title, required String subtitle}) async {
    final keys = await PhoneKeys.publicKeys(server);
    final ts = _ts;
    final data = await _post('/api/app/pair', {
      'code': code,
      'name': name,
      'public_key': keys.list,
      'approval_key': keys.approval,
      'ts': ts,
      'sig': await PhoneKeys.signList(server, 'pair\n$code\n$ts'),
      'approval_sig': await PhoneKeys.signApproval(server, 'pair-approval\n$code\n$ts', title: title, subtitle: subtitle),
    });
    return (device: data['device_id'] as String, name: '${data['name'] ?? ''}', org: '${data['business'] ?? ''}');
  }

  /// Tells the server where to push ("a sign-in is waiting"). Signed with the listing key over the token itself.
  Future<void> registerPush(String token) async {
    final ts = _ts;
    await _post('/api/app/push-token', {'device_id': deviceId, 'token': token, 'ts': ts, 'sig': await PhoneKeys.signList(server, 'push\n$deviceId\n$token\n$ts')});
  }

  Future<List<Challenge>> waiting() async {
    final ts = _ts;
    final data = await _post('/api/app/challenges', {'device_id': deviceId, 'ts': ts, 'sig': await PhoneKeys.signList(server, 'list\n$deviceId\n$ts')});
    return (data['challenges'] as List)
        .map((c) => Challenge(c['id'] as String, '${c['ip'] ?? ''}', '${c['agent'] ?? ''}', (c['seconds'] as num).toInt(), change: c['purpose'] == 'confirm'))
        .toList();
  }

  /// Which computer shows the QR code this phone scanned.
  Future<({String ip, String agent, bool elsewhere})> scanned(String code) async {
    final ts = _ts;
    final d = await _post('/api/app/qr', {'device_id': deviceId, 'code': code, 'ts': ts, 'sig': await PhoneKeys.signList(server, 'qr\n$deviceId\n$code\n$ts')});
    return (ip: '${d['ip'] ?? ''}', agent: '${d['agent'] ?? ''}', elsewhere: d['elsewhere'] == true);
  }

  Future<bool> answerScan(String code, bool approve, {required String title, required String subtitle}) async {
    final ts = _ts;
    final sig = await PhoneKeys.signApproval(server, 'qr-answer\n$code\n$approve\n$ts', title: title, subtitle: subtitle);
    return (await _post('/api/app/qr', {'device_id': deviceId, 'code': code, 'approve': approve, 'ts': ts, 'sig': sig}))['status'] == 'approved';
  }

  /// `choice` is the number the person typed; the server never sends it here. approve=false is the "it was not me" button.
  Future<bool> answer(String challenge, int choice, bool approve, {required String title, required String subtitle}) async {
    final ts = _ts;
    final sig = await PhoneKeys.signApproval(server, 'answer\n$challenge\n$choice\n$approve\n$ts', title: title, subtitle: subtitle);
    final data = await _post('/api/app/challenges/answer', {'device_id': deviceId, 'challenge_id': challenge, 'choice': choice, 'approve': approve, 'ts': ts, 'sig': sig});
    return data['status'] == 'approved';
  }
}

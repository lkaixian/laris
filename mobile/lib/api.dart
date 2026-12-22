import 'dart:convert';

import 'package:http/http.dart' as http;

import 'keys.dart';

class ApiError implements Exception {
  ApiError(this.code, this.message);
  final String code, message;
  @override
  String toString() => message;
}

class Challenge {
  Challenge(this.id, this.options, this.ip, this.agent, this.seconds);
  final String id, ip, agent;
  final List<int> options;
  final int seconds;
}

/// https only: a sign-in approval over plain http could be read and replayed on the way.
String? cleanServer(String input) {
  var s = input.trim();
  if (s.isEmpty) return null;
  if (!s.contains('://')) s = 'https://$s';
  final u = Uri.tryParse(s);
  if (u == null || u.scheme != 'https' || u.host.isEmpty || u.hasQuery || u.hasFragment || (u.path.isNotEmpty && u.path != '/')) return null;
  return 'https://${u.host}${u.hasPort ? ':${u.port}' : ''}';
}

class Api {
  Api(this.server, [this.deviceId]);
  final String server;
  final String? deviceId;

  int get _ts => DateTime.now().millisecondsSinceEpoch ~/ 1000;

  Future<Map<String, dynamic>> _post(String path, Map<String, dynamic> body) async {
    final http.Response r;
    try {
      r = await http.post(Uri.parse('$server$path'), headers: {'Content-Type': 'application/json'}, body: jsonEncode(body)).timeout(const Duration(seconds: 15));
    } catch (_) {
      throw ApiError('network', 'Cannot reach the server.');
    }
    final data = r.body.isEmpty ? <String, dynamic>{} : jsonDecode(r.body) as Map<String, dynamic>;
    if (r.statusCode >= 200 && r.statusCode < 300) return data;
    final e = (data['error'] ?? {}) as Map<String, dynamic>;
    throw ApiError('${e['code'] ?? 'error'}', '${e['message'] ?? 'Request failed (${r.statusCode})'}');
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
        .map((c) => Challenge(c['id'] as String, (c['options'] as List).cast<int>(), '${c['ip'] ?? ''}', '${c['agent'] ?? ''}', (c['seconds'] as num).toInt()))
        .toList();
  }

  /// `choice` is the number the person tapped. approve=false is the "it was not me" button.
  Future<bool> answer(String challenge, int choice, bool approve, {required String title, required String subtitle}) async {
    final ts = _ts;
    final sig = await PhoneKeys.signApproval('answer\n$challenge\n$choice\n$approve\n$ts', title: title, subtitle: subtitle);
    final data = await _post('/api/app/challenges/answer', {'device_id': deviceId, 'challenge_id': challenge, 'choice': choice, 'approve': approve, 'ts': ts, 'sig': sig});
    return data['status'] == 'approved';
  }
}

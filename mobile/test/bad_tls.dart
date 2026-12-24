// Run by hand (it goes out to the internet): flutter test test/bad_tls.dart
// The app must refuse a server that cannot prove who it is. badssl.com exists for this test; nothing about anyone is sent.
import 'package:flutter_test/flutter_test.dart';
import 'package:laris_approve/api.dart';

void main() {
  for (final host in ['expired', 'wrong.host', 'self-signed', 'untrusted-root', 'tls-v1-0:1010', 'tls-v1-1:1011', 'rc4']) {
    final h = host.split(':');
    final at = 'https://${h[0]}.badssl.com${h.length > 1 ? ':${h[1]}' : ''}';
    test('refuses $at', () async {
      await expectLater(Api(at).get('/', 'not-a-real-token'), throwsA(isA<ApiError>().having((e) => e.code, 'code', 'network')));
    });
  }
  test('and reaches a good one', () => Api('https://sha256.badssl.com').get('/', 'not-a-real-token'));
}

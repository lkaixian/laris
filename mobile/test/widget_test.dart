import 'package:flutter_test/flutter_test.dart';
import 'package:laris_approve/api.dart';

void main() {
  test('only https server addresses are accepted, and they are cleaned', () {
    expect(cleanServer('laris.larmkx.com'), 'https://laris.larmkx.com');
    expect(cleanServer(' https://laris.example.my:8443/ '), 'https://laris.example.my:8443');
    expect(cleanServer('http://laris.larmkx.com'), isNull);
    expect(cleanServer('https://x.test/path'), isNull);
    expect(cleanServer('https://x.test?a=1'), isNull);
    expect(cleanServer(''), isNull);
  });

  test('a missing server is told apart from a refused request', () {
    expect(ApiError('network', 'x').serviceDown, isTrue);
    expect(ApiError('error', 'x', 502).serviceDown, isTrue);
    expect(ApiError('error', 'x', 503).serviceDown, isTrue, reason: "a proxy's own page");
    expect(ApiError('db_unavailable', 'x', 503).serviceUnavailable, isTrue);
    expect(ApiError('bad_device', 'x', 401).serviceDown, isFalse);
    expect(ApiError('invalid_request', 'x', 422).serviceUnavailable, isFalse);
  });
}

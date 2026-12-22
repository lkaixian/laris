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
}

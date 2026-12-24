import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:laris_approve/api.dart';
import 'package:laris_approve/main.dart';

void main() {
  testWidgets('approving needs the two digits; refusing does not', (tester) async {
    final sent = <(int, bool)>[];
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: SignInCard(c: Challenge('c1', '1.2.3.4', 'Chrome', 90), busy: false, onAnswer: (n, yes) => sent.add((n, yes))))));
    await tester.tap(find.byType(FilledButton));
    await tester.enterText(find.byType(TextField), '4');
    await tester.pump();
    await tester.tap(find.byType(FilledButton));
    expect(sent, isEmpty);
    await tester.enterText(find.byType(TextField), '47');
    await tester.pump();
    await tester.tap(find.byType(FilledButton));
    await tester.tap(find.byType(TextButton));
    expect(sent, [(47, true), (0, false)]);
  });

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

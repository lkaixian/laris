import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:laris_approve/accounts.dart';
import 'package:laris_approve/api.dart';
import 'package:laris_approve/keys.dart';
import 'package:laris_approve/main.dart';
import 'package:shared_preferences/shared_preferences.dart';

const cloud = 'https://laris.test', own = 'https://kedai.test';

void main() {
  final asked = <MethodCall>[]; // of the phone's key store
  var known = <String>{}; // the devices the servers still have
  final sent = <(String, Map<String, dynamic>)>[];

  setUp(() {
    asked.clear(); sent.clear(); known = {'d1', 'd2', 'd3'};
    PhoneKeys.firstServer = '';
    TestWidgetsFlutterBinding.ensureInitialized().defaultBinaryMessenger.setMockMethodCallHandler(const MethodChannel('laris/keys'), (c) async {
      asked.add(c);
      return c.method == 'sign' ? 'sig' : null;
    });
    Api.connect = () => MockClient((q) async {
      final b = jsonDecode(q.body) as Map<String, dynamic>, d = b['device_id'];
      sent.add((q.url.toString(), b));
      if (!known.contains(d)) return http.Response('{"error":{"code":"bad_device","message":"gone"}}', 401);
      if (q.url.path.endsWith('/answer')) return http.Response('{"status":"approved"}', 200);
      return http.Response(jsonEncode({'challenges': [if (d == 'd2') {'id': 'c2', 'ip': '1.2.3.4', 'agent': 'Chrome', 'seconds': 90}]}), 200);
    });
    Api.redial();
  });

  Future<SharedPreferences> kept(Map<String, Object> v) { SharedPreferences.setMockInitialValues(v); return SharedPreferences.getInstance(); }
  Map<String, Object> two() => {'device': 'd1', 'accounts': jsonEncode([Account(cloud, 'd1', name: 'Aina', org: 'Kedai Ali'), Account(own, 'd2', name: 'Boss', org: 'Papan Tanda')])};

  test('the account of build 8 stays, with the keys it had; another server gets keys of its own', () async {
    final p = await kept({'server': cloud, 'device': 'd1', 'signs_in': true});
    final a = Accounts(p);
    expect((a.current!.device, a.current!.signsIn), ('d1', true));
    await a.add(Account(own, 'd2'));
    for (final x in a.all) { await x.api.waiting(); }
    expect(asked.map((c) => (c.arguments as Map)['server']), ['', own]);
    final again = Accounts(p); // the app was closed and opened
    expect((again.all.length, again.current!.device, PhoneKeys.firstServer), (2, 'd2', cloud));
  });

  test('a server\'s keys are deleted with its last account only', () async {
    final a = Accounts(await kept({'server': cloud, 'device': 'd1'}));
    await a.add(Account(cloud, 'd3'));
    await a.add(Account(own, 'd2'));
    await a.remove(a.all.first);
    expect(asked.where((c) => c.method == 'reset'), isEmpty);
    await a.remove(a.all.first);
    expect((asked.single.method, (asked.single.arguments as Map)['server']), ('reset', ''));
    expect((a.current!.device, PhoneKeys.firstServer), ('d2', ''));
  });

  testWidgets('a sign-in for the other account is shown with its name, and answered at its own server', (tester) async {
    await tester.pumpWidget(MaterialApp(home: Root(await kept(two()))));
    await tester.pumpAndSettle();
    expect(find.text('Papan Tanda, Boss'), findsOneWidget);
    await tester.enterText(find.byType(TextField), '47');
    await tester.pump();
    await tester.tap(find.text('Approve'));
    await tester.pump();
    final (url, body) = sent.lastWhere((s) => s.$1.endsWith('/answer'));
    expect((url, body['device_id'], body['choice']), ('$own/api/app/challenges/answer', 'd2', 47));
    expect((asked.lastWhere((c) => (c.arguments as Map?)?['approval'] == true).arguments as Map)['server'], own);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('switching, and an account removed on the website goes alone', (tester) async {
    final p = await kept(two());
    await tester.pumpWidget(MaterialApp(home: Root(p)));
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Accounts'));
    await tester.pumpAndSettle();
    expect(find.text('Add another account'), findsOneWidget);
    await tester.tap(find.text('Papan Tanda'), warnIfMissed: false); // the menu row takes the tap, not its text
    await tester.pumpAndSettle();
    expect(p.getString('device'), 'd2');
    known = {'d1'};
    await tester.pump(const Duration(seconds: 3));
    await tester.pumpAndSettle();
    expect(Accounts(p).all.single.device, 'd1');
    expect(find.text('Someone is signing in'), findsNothing);
    known = {};
    await tester.pump(const Duration(seconds: 3));
    await tester.pumpAndSettle();
    expect(find.text('Sign in to LARIS'), findsOneWidget); // nobody left: the first page
  });
}

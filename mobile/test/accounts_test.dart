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
import 'package:laris_approve/scan.dart';
import 'package:shared_preferences/shared_preferences.dart';

const cloud = 'https://laris.test', own = 'https://kedai.test';

void main() {
  final asked = <MethodCall>[]; // of the phone's key store
  String? camera; // the text of the QR code the scanner in the app read
  Map<String, String>? scanned; // what the camera page handed over
  var elsewhere = false, session = false;
  var known = <String>{}; // the devices the servers still have
  final sent = <(String, Map<String, dynamic>)>[];

  setUp(() {
    asked.clear(); sent.clear(); scanned = null; elsewhere = false; session = false; known = {'d1', 'd2', 'd3'};
    PhoneKeys.firstServer = '';
    TestWidgetsFlutterBinding.ensureInitialized().defaultBinaryMessenger.setMockMethodCallHandler(const MethodChannel('laris/keys'), (c) async {
      if (c.method == 'scan') return camera;
      if (c.method == 'takeScan') { final s = scanned; scanned = null; return s; }
      asked.add(c);
      return c.method == 'sign' ? 'sig' : null;
    });
    Api.connect = () => MockClient((q) async {
      final b = jsonDecode(q.body) as Map<String, dynamic>, d = b['device_id'];
      sent.add((q.url.toString(), b));
      if (q.url.path == '/api/shops' && q.headers['authorization'] == 'Bearer t') return http.Response('{"id":"s1","name":"Kedai Pautan"}', 201);
      if (!known.contains(d)) return http.Response('{"error":{"code":"bad_device","message":"gone"}}', 401);
      if (q.url.path == '/api/app/session' && session) return http.Response('{"token":"t"}', 200);
      if (q.url.path == '/api/app/session') return http.Response('{"error":{"code":"slow","message":"later"}}', 503);
      if (q.url.path == '/api/app/qr') return http.Response(jsonEncode(b.containsKey('approve') ? {'status': b['approve'] == true ? 'approved' : 'denied'} : {'ip': '1.2.3.4', 'agent': 'Mozilla/5.0 (Windows NT 10.0) Chrome/140 Safari/537', 'elsewhere': elsewhere, 'seconds': 100}), 200);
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

  const code = 'AbCdEfGhIjKlMnOpQrSt_-';
  Map<String, Object> able() => {'device': 'd1', 'accounts': jsonEncode([Account(cloud, 'd1', name: 'Aina', org: 'Kedai Ali', signsIn: true), Account(own, 'd2', name: 'Boss', org: 'Papan Tanda', signsIn: true)])};
  Future<void> open(WidgetTester tester, Map<String, Object> v) async {
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 2.5;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(MaterialApp(home: Root(await kept(v))));
    await tester.pumpAndSettle();
  }

  testWidgets('a scanned code signs the computer in with the account of that server', (tester) async {
    scanned = {'at': own, 's': code};
    await open(tester, able());
    expect(find.text('Sign in this computer?'), findsOneWidget);
    expect(sent.where((s) => s.$1.endsWith('/session')), isEmpty); // no fingerprint question of the board's underneath
    expect(find.text('Chrome, Windows'), findsOneWidget);
    expect((find.text('Papan Tanda').evaluate().length, find.text('Kedai Ali').evaluate().length), (1, 0));
    expect(sent.where((s) => s.$2.containsKey('approve')), isEmpty); // looking is not saying yes
    await tester.tap(find.text('Sign in the computer'));
    await tester.pumpAndSettle();
    final (url, body) = sent.lastWhere((s) => s.$2.containsKey('approve'));
    expect((url, body['device_id'], body['code'], body['approve']), ('$own/api/app/qr', 'd2', code, true));
    expect((asked.lastWhere((c) => c.method == 'sign').arguments as Map)['approval'], true);
    expect(find.text('Done. The computer is signed in.'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('the scanner in the app reads the same codes, and nothing else', (tester) async {
    await open(tester, able());
    Future<void> scan(String? text) async {
      camera = text;
      await tester.tap(find.byIcon(Icons.account_circle_outlined));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Scan a QR code'));
      await tester.pumpAndSettle();
    }
    await scan(null); // went back
    expect(find.byType(SnackBar), findsNothing);
    for (final bad in ['https://evil.test/', '$own/#/scan?s=short', '$own/#/scan?s=$code&x=1', 'https://a@$own/#/scan?s=$code', 'WIFI:S:x;;']) {
      await scan(bad);
      expect(find.textContaining('not a QR code this app can use'), findsOneWidget, reason: bad);
      ScaffoldMessenger.of(tester.element(find.byIcon(Icons.account_circle_outlined))).clearSnackBars();
      await tester.pumpAndSettle();
    }
    await scan('$own/#/scan?s=$code');
    expect(find.text('Sign in this computer?'), findsOneWidget);
    expect(sent.last.$1, '$own/api/app/qr');
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('the code of this LARIS says what to do next', (tester) async {
    scanned = {'at': cloud};
    await open(tester, {});
    expect(find.text('Code scanned. Now press Sign in.'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('a computer on another connection waits for the tick', (tester) async {
    scanned = {'at': cloud, 's': code}; elsewhere = true;
    await open(tester, able());
    await tester.tap(find.text('Sign in the computer'));
    await tester.pumpAndSettle();
    expect(sent.where((s) => s.$2.containsKey('approve')), isEmpty);
    await tester.tap(find.text('The computer is in front of me'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Sign in the computer'));
    await tester.pumpAndSettle();
    expect(sent.last.$2['approve'], true);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('another shop\'s link goes to the account that was chosen', (tester) async {
    const link = 'eE1K_8Qk2nAbCdEfGhIjKlMnOpQrStUv';
    scanned = {'at': 'https://buyer.test', 'l': link}; session = true;
    await open(tester, able());
    expect(find.text('Link this shop?'), findsOneWidget);
    await tester.tap(find.text('Papan Tanda'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Link this shop'));
    await tester.pumpAndSettle();
    final (url, body) = sent.lastWhere((s) => s.$1.endsWith('/api/shops'));
    expect((url, body['supplier_link']), ('$own/api/shops', 'https://buyer.test/#/s/$link'));
    expect(find.textContaining('Linked. Orders from Kedai Pautan'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('a phone that is not signed in there is sent to sign in, and a plain http address is refused', (tester) async {
    scanned = {'at': 'https://new.test', 's': code};
    await open(tester, able());
    expect(find.text('Sign in on this phone first. Then scan the code again.'), findsOneWidget);
    expect(sent.where((s) => s.$1.contains('/api/app/qr')), isEmpty);
    await tester.tap(find.byType(BackButton)); // not now: the app as it was
    await tester.pumpAndSettle();
    expect(find.text('Papan Tanda, Boss'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
    expect(Scan.read({'at': 'http://192.168.1.20:5000', 's': code}), null);
  });
}

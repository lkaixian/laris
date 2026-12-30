import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:laris_approve/api.dart';
import 'package:laris_approve/board.dart';
import 'package:laris_approve/customers.dart';
import 'package:laris_approve/deliveries.dart';
import 'package:laris_approve/desk.dart';
import 'package:laris_approve/jobs.dart';
import 'package:laris_approve/main.dart';
import 'package:laris_approve/safety.dart';

void main() {
  workTests();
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

  testWidgets('a change to the account is not called a sign-in', (tester) async {
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: SignInCard(c: Challenge('c1', '1.2.3.4', 'Chrome', 90, change: true), busy: false, onAnswer: (_, _) {}))));
    expect(find.text('Someone is signing in'), findsNothing);
    expect(find.text('A change to your account is waiting'), findsOneWidget);
  });

  testWidgets('a rooted phone is warned on every page and asked once more', (tester) async {
    var state = 'rooted';
    TestWidgetsFlutterBinding.ensureInitialized().defaultBinaryMessenger.setMockMethodCallHandler(const MethodChannel('laris/keys'), (c) async => c.method == 'safety' ? state : null);
    addTearDown(() => safety.value = '');
    final said = <bool>[];
    await tester.pumpWidget(MaterialApp(builder: (_, page) => PhoneGuard(child: page!), home: Scaffold(body: Builder(builder: (c) => TextButton(onPressed: () async => said.add(await sureOnThisPhone(c)), child: const Text('go'))))));
    await tester.pumpAndSettle();
    expect(find.textContaining('This phone is rooted'), findsOneWidget);
    for (final answer in ['Stop', 'It is me, go on']) {
      await tester.tap(find.text('go'));
      await tester.pumpAndSettle();
      await tester.tap(find.text(answer));
      await tester.pumpAndSettle();
    }
    expect(said, [false, true]);
    state = 'developer'; // seen when the app comes back; a warning, no extra question
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.pumpAndSettle();
    expect(find.textContaining('Developer options are on'), findsOneWidget);
    await tester.tap(find.text('go'));
    await tester.pumpAndSettle();
    expect(said, [false, true, true]);
    state = '';
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.pumpAndSettle();
    expect(find.byIcon(Icons.warning_amber_rounded), findsNothing);
  });

  test('only https server addresses are accepted, and they are cleaned', () {
    expect(cleanServer('larisniaga.com'), 'https://larisniaga.com');
    expect(cleanServer(' https://laris.example.my:8443/ '), 'https://laris.example.my:8443');
    expect(cleanServer('http://larisniaga.com'), isNull);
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

  test('needs you: the same three at most, in the website\'s order', () {
    final l = needsYou({'needs_review': 2, 'customer_replies': [1, 2, 3], 'followups_pending': null, 'jobs_overdue': 4, 'readiness_open': 9});
    expect(l.map((i) => (i.n, i.page)), [(2, 'tracker/review'), (3, 'tracker'), (4, 'jobs?overdue')]);
    expect(needsYou({'enquiries_waiting': 2, 'drafts_waiting': 1}).map((i) => (i.n, i.page)), [(2, 'inbox'), (1, 'approvals')]);
    expect(needsYou({'needs_review': 0, 'customer_replies': []}), isEmpty);
  });
}

void workTests() {
  test('phone numbers become WhatsApp numbers', () {
    expect(waNumber('012-345 6789'), '60123456789');
    for (final n in ['+60 12 345 6789', '+60 (0)12 345 6789', '0060 12 345 6789']) { expect(waNumber(n), '60123456789'); }
    expect(waNumber('+65 8123 4567'), '6581234567');
    expect(waNumber('ask Ali'), isNull);
    expect(waNumber(null), isNull);
  });

  test('enquiries: the longest wait first, the answered ones last', () {
    final l = byWait([{'id': 1, 'waiting_minutes': 5, 'responded_at': null}, {'id': 2, 'waiting_minutes': 900, 'responded_at': 'x'}, {'id': 3, 'waiting_minutes': 300, 'responded_at': null}]);
    expect(l.map((e) => e['id']), [3, 1, 2]);
  });

  test('jobs: late, then by day, empty days left out, and one person\'s only', () {
    final a = {'overdue': [{'id': 'a', 'assignee': {'id': 'me'}}], 'unscheduled': [], 'days': [{'date': '2026-12-25', 'jobs': []}, {'date': '2026-12-26', 'jobs': [{'id': 'b', 'assignee': null}]}]};
    expect(jobGroups(a, null).map((g) => (g.late, g.jobs.single['id'])), [(true, 'a'), (false, 'b')]);
    expect(jobGroups(a, 'me').single.jobs.single['id'], 'a');
  });

  test('the whole route needs two addresses, and an address cannot add its own parts', () {
    expect(wholeRoute(['Jalan 1']), isNull);
    expect(wholeRoute(['A & B', 'Jalan 2']), endsWith('destination=Jalan%202&waypoints=A%20%26%20B'));
  });

  testWidgets('Home shows what has arrived and does not wait for the customer list', (tester) async {
    final api = SlowInbox(2), desk = Desk(api);
    await desk.unlock();
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: Board(desk: desk, onTab: (_) {}))));
    await tester.pump();
    expect(find.text('jobs are overdue'), findsOneWidget);
    api.inbox.complete({'enquiries': [{'responded_at': null}]});
    await tester.pump();
    await tester.pump();
    expect(desk.waiting, 1);
    expect(desk.seen.keys, containsAll(['/api/inbox', '/api/dashboard']));
    desk.lock();
    expect(desk.seen, isEmpty);
    final quiet = Desk(SlowInbox(0));
    await quiet.unlock();
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: Board(key: UniqueKey(), desk: quiet, onTab: (_) {}))));
    await tester.pump();
    expect(find.textContaining('All clear'), findsNothing); // the customers are not counted yet
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('a customer who wrote in a chat is answered from the app, and what they write back shows', (tester) async {
    tester.view.physicalSize = const Size(1200, 6000);
    addTearDown(tester.view.reset);
    final api = ChatApi(), desk = Desk(api);
    await desk.unlock();
    Map<String, dynamic> asked(bool chat) => {'id': 'q1', 'customer': 'Siti', 'channel': 'telegram', 'status': 'new', 'text': '5 signs?', 'responded_at': null, 'waiting_minutes': 5, 'can_reply': chat, 'with_person': true, 'thread': []};
    await tester.pumpWidget(MaterialApp(home: EnquiryPage(desk: desk, e: asked(false))));
    expect(find.byType(TextField), findsNothing); // a web form has no chat
    await tester.pumpWidget(MaterialApp(home: EnquiryPage(key: UniqueKey(), desk: desk, e: asked(true))));
    final send = find.widgetWithText(FilledButton, 'Send');
    expect(tester.widget<FilledButton>(send).onPressed, isNull);
    await tester.enterText(find.byType(TextField), ' Ready on Friday. ');
    await tester.pump();
    await tester.tap(send);
    await tester.pumpAndSettle();
    expect((api.to, api.said), ('/api/inbox/q1/reply', 'Ready on Friday.'));
    expect(tester.widget<TextField>(find.byType(TextField)).controller!.text, isEmpty);
    expect(find.text('Ready on Friday.'), findsOneWidget);
    api.back = 'Thank you';
    await tester.pump(const Duration(seconds: 21));
    await tester.pump();
    expect(find.text('Thank you'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('a delivery is only signed with a name, a signature and the tick', (tester) async {
    tester.view.physicalSize = const Size(1200, 6000);
    addTearDown(tester.view.reset);
    final api = FakeApi();
    await tester.pumpWidget(MaterialApp(home: SignPage(api: api, token: 't', paper: 'DO-1')));
    await tester.pumpAndSettle();
    expect(find.text('Acrylic sign'), findsOneWidget);
    Future<void> confirm() async { await tester.ensureVisible(find.byType(FilledButton)); await tester.tap(find.byType(FilledButton)); await tester.pump(); }
    await confirm();
    expect(find.textContaining('full name'), findsOneWidget);
    await tester.enterText(find.byType(TextField).first, 'Siti');
    await confirm();
    expect(find.textContaining('Sign in the box'), findsOneWidget);
    await tester.ensureVisible(find.bySemanticsLabel('Box to sign in with a finger'));
    await tester.drag(find.bySemanticsLabel('Box to sign in with a finger'), const Offset(80, 20));
    await confirm();
    expect(find.textContaining('Tick the box'), findsOneWidget);
    await tester.tap(find.byType(CheckboxListTile));
    await tester.pump();
    await tester.runAsync(() async { await confirm(); await Future<void>.delayed(const Duration(milliseconds: 300)); });
    expect(api.sent?['name'], 'Siti');
    expect(api.sent?['mark'], startsWith('data:image/png;base64,iVBOR'));
  });
}

class SlowInbox extends Api {
  SlowInbox(this.late) : super('https://x.test');
  final int late;
  final inbox = Completer<Map<String, dynamic>>();
  @override
  Future<String> signIn({required String title, required String subtitle}) async => 't';
  @override
  Future<Map<String, dynamic>> get(String path, String token) async => switch (path) {
    '/api/me' => {'name': 'Aina', 'permissions': ['manage_contacts'], 'hidden_screens': []},
    '/api/inbox' => await inbox.future,
    _ => {'jobs_overdue': late},
  };
}

class ChatApi extends Api {
  ChatApi() : super('https://x.test');
  String? to, said, back;
  @override
  Future<String> signIn({required String title, required String subtitle}) async => 't';
  @override
  Future<Map<String, dynamic>> post(String path, String token, Map<String, dynamic> body) async { to = path; said = '${body['text']}'; return {'id': 'q1'}; }
  @override
  Future<Map<String, dynamic>> get(String path, String token) async => path == '/api/me' ? {'name': 'Aina', 'permissions': ['manage_contacts'], 'hidden_screens': []} : {'enquiries': [
    if (said != null) {'id': 'q1', 'responded_at': 'x', 'waiting_minutes': 6, 'thread': [{'direction': 'out', 'text': said, 'created_at': '2026-12-28T01:00:00+08:00'}, if (back != null) {'direction': 'in', 'text': back, 'created_at': '2026-12-28T01:01:00+08:00'}]},
  ]};
}

class FakeApi extends Api {
  FakeApi() : super('https://x.test');
  Map<String, dynamic>? sent;
  @override
  Future<Map<String, dynamic>> delivery(String link) async => {'notice': 'n', 'issuer': {'name': 'Shop'}, 'delivery_order': {'lines': [{'description': 'Acrylic sign', 'qty': '2', 'uom': 'pcs'}]}};
  @override
  Future<Map<String, dynamic>> signDelivery(String link, Map<String, dynamic> body) async => sent = body;
}

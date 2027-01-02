import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:laris_approve/accounts.dart';
import 'package:laris_approve/api.dart';
import 'package:laris_approve/customers.dart';
import 'package:laris_approve/deliveries.dart';
import 'package:laris_approve/desk.dart';
import 'package:laris_approve/main.dart';
import 'package:laris_approve/slip.dart';
import 'package:laris_approve/start.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Every page on a small phone in each of the four languages. A line that does not fit makes the test fail by itself.
void main() {
  tearDown(() => accountLanguage = '');
  for (final lang in ['en', 'ms', 'zh', 'ta']) {
    testWidgets('every page fits a small phone: $lang', (tester) async {
      tester.view..physicalSize = const Size(720, 1440)..devicePixelRatio = 2;
      addTearDown(tester.view.reset);
      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(const MethodChannel('laris/keys'), (c) async => c.method == 'sign' ? 'sig' : null);
      final api = Shop(lang), account = Account(api.server, 'd1', signsIn: true, name: 'Aina', org: 'Kedai Papan Tanda Ali')..api = api;
      final desk = Desk(api);
      await desk.unlock();
      expect(accountLanguage, lang);
      Future<void> show(String name, Widget page) async {
        await tester.pumpWidget(MaterialApp(key: UniqueKey(), debugShowCheckedModeBanner: false, theme: ThemeData(useMaterial3: true), home: page));
        await tester.pump(const Duration(seconds: 1));
        await tester.pump(const Duration(seconds: 1));
        await shot(name, lang);
      }
      Future<void> leave(Account _) async {}
      await show('start', StartPage(prefs: prefs, onPaired: leave));
      await show('pair', PairPage(onPaired: leave));
      await show('home', WaitingPage(account: account, all: [account], onUnpair: leave, onConnect: () async => null, onUse: leave, onAdd: () {}, onKnown: () async {}));
      for (final (i, tab) in ['customers', 'jobs', 'deliveries'].indexed) {
        await tester.tap(find.byType(NavigationDestination).at(i + 1));
        await tester.pump(const Duration(seconds: 1));
        await tester.pump(const Duration(seconds: 1));
        await shot(tab, lang);
      }
      await show('enquiry', EnquiryPage(desk: desk, e: ((await api.get('/api/inbox', 't'))['enquiries'] as List).first as Map<String, dynamic>));
      await show('sign', SignPage(api: api, token: 't', paper: 'DO-2026-0001'));
      await show('slip', SlipPage(desk: desk, photo: _dot));
      await tester.pumpWidget(const SizedBox());
    });
  }
}

Future<void> shot(String name, String lang) async {}

final _dot = Uint8List.fromList([137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 0, 1, 0, 0, 0, 1, 8, 6, 0, 0, 0, 31, 21, 196, 137, 0, 0, 0, 13, 73, 68, 65, 84, 120, 156, 99, 248, 255, 255, 63, 0, 5, 254, 2, 254, 167, 53, 129, 132, 0, 0, 0, 0, 73, 69, 78, 68, 174, 66, 96, 130]);

class Shop extends Api {
  Shop(this.lang) : super('https://x.test', 'd1');
  final String lang;
  @override
  Future<String> signIn({required String title, required String subtitle}) async => 't';
  @override
  Future<List<Challenge>> waiting() async => [Challenge('c1', '1.2.3.4', 'Mozilla/5.0 (Windows NT 10.0) Chrome/140 Safari/537', 90)];
  @override
  Future<Map<String, dynamic>> delivery(String link) async => {'issuer': {'name': 'Kedai Papan Tanda Ali'}, 'notice': '', 'delivery_order': {'lines': [{'description': 'Acrylic sign 60 x 90 cm', 'qty': 12, 'uom': 'pcs'}]}};
  @override
  Future<Map<String, dynamic>> upload(String path, String token, String field, Uint8List bytes) async => {'amount': '1250.00', 'reference': 'MBB123', 'paid_on': '2026-12-31', 'payer': 'Siti'};
  @override
  Future<Map<String, dynamic>> get(String path, String token) async {
    final job = {'id': 'j1', 'label': 'QT-2026-0001', 'customer': 'Restoran Seri Melaka Sdn Bhd', 'summary': '2 banners', 'status': 'todo', 'priority': 'high', 'due_on': '2026-12-31', 'assignee': null};
    return switch (path.split('?').first) {
      '/api/me' => {'id': 'u1', 'name': 'Aina', 'language': lang, 'org': {'name': 'Kedai Papan Tanda Ali'}, 'permissions': ['manage_contacts', 'issue_delivery', 'record_payments'], 'hidden_screens': []},
      '/api/inbox' => {'enquiries': [
        {'id': 'q1', 'customer': 'Restoran Seri Melaka', 'channel': 'telegram', 'status': 'new', 'text': '2 banners?', 'responded_at': null, 'waiting_minutes': 5000, 'late': true, 'can_reply': true, 'with_person': true, 'phone': '012-345 6789', 'email': 'a@b.test', 'thread': []},
        {'id': 'q2', 'customer': 'Siti', 'channel': 'web', 'status': 'new', 'text': '1 sign?', 'responded_at': 'x', 'waiting_minutes': 50, 'doc_no': 'QT-2026-0002'},
      ]},
      '/api/dashboard' => {'needs_review': 2, 'customer_replies': 3, 'payments_to_check': 4},
      '/api/jobs/agenda' => {'overdue': [job], 'days': [{'date': '2026-12-31', 'jobs': [job]}, {'date': '2027-01-01', 'jobs': []}, {'date': '2027-01-02', 'jobs': [job]}], 'unscheduled': [job]},
      '/api/route' => {'items': [for (final n in ['1', '2']) {'job_id': 'j$n', 'customer': 'Restoran Seri Melaka', 'label': 'QT-1', 'address': '$n Jalan Besar, 86400 Parit Raja', 'delivery_orders': 'DO-2026-000$n', 'phone': '012-345 6789'}]},
      '/api/jobs' => {'items': [job]},
      _ => {},
    };
  }
}

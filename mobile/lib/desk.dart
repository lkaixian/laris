import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api.dart';
import 'keys.dart';
import 'main.dart';

/// The signed-in session every tab shares. It lives in memory only, starts with a fingerprint, and is forgotten after five minutes away.
class Desk extends ChangeNotifier {
  Desk(this.api);
  final Api api;
  Map<String, dynamic>? me;
  String problem = '';
  bool busy = false;
  String? _token;
  DateTime? _left;

  /// The last answer to each list, to show while a new one is on its way. Gone when the app locks.
  final seen = <String, Map<String, dynamic>>{};

  /// Enquiries nobody has answered, for Home and the mark on the tab.
  int waiting = 0;

  bool get isAway => _left != null;
  bool get hasCustomers => can('manage_contacts') && shows('inbox');
  bool get hasJobs => shows('jobs');
  bool get hasDeliveries => can('issue_delivery') && shows('route');
  bool _gone = false;
  @override
  void dispose() { _gone = true; super.dispose(); }
  @override
  void notifyListeners() { if (!_gone) super.notifyListeners(); } // an answer may come after the app moved on

  bool get open => _token != null && me != null;
  bool can(String permission) => (me?['permissions'] as List?)?.contains(permission) ?? false;
  /// False for a part the owner or the licence switched off (GET /api/me `hidden_screens`).
  bool shows(String screen) => !((me?['hidden_screens'] as List?)?.contains(screen) ?? false);

  Future<void> unlock() async {
    if (busy) return;
    busy = true; problem = ''; notifyListeners();
    try {
      _token = await api.signIn(title: tr('Sign in to LARIS', 'Log masuk ke LARIS'), subtitle: Uri.parse(api.server).host);
      await refresh();
    } on PlatformException catch (e) {
      if (e.code != 'cancelled') problem = tr('Could not confirm. Try again.', 'Tidak dapat mengesahkan. Cuba lagi.');
    } on ApiError catch (e) {
      problem = say(e);
    } finally {
      busy = false; notifyListeners();
    }
  }

  Future<void> refresh() async {
    me = await call('/api/me');
    if (me!['language'] is String && me!['language'] != accountLanguage) {
      accountLanguage = me!['language'] as String;
      unawaited(SharedPreferences.getInstance().then((p) => p.setString('language', accountLanguage)));
    }
    notifyListeners();
  }

  Future<void> countWaiting() async {
    if (!hasCustomers) return;
    final l = (await call('/api/inbox'))['enquiries'] as List;
    waiting = l.where((e) => (e as Map)['responded_at'] == null).length;
    notifyListeners();
  }

  /// One request as this person. A session the server no longer knows locks the app.
  Future<Map<String, dynamic>> call(String path, {Map<String, dynamic>? body, Uint8List? image}) async {
    final t = _token;
    if (t == null) throw ApiError('locked', tr('Unlock first.', 'Buka kunci dahulu.'), 401);
    try {
      if (image != null) return await api.upload(path, t, 'image', image);
      if (body != null) return await api.post(path, t, body);
      final d = await api.get(path, t);
      if (_token == t) seen[path] = d;
      return d;
    } on ApiError catch (e) {
      if (e.status == 401 && _token == t) lock();
      rethrow;
    }
  }

  void lock() { _token = null; me = null; waiting = 0; seen.clear(); notifyListeners(); }

  void away(bool gone) {
    if (gone) { _left = DateTime.now(); return; }
    final left = _left;
    _left = null;
    Api.redial(); // a connection from before the pause may be dead
    if (open && left != null && DateTime.now().difference(left).inMinutes >= 5) lock();
  }

  /// A page of the website, in the phone's browser.
  void web(String page) => go('${api.server}/#/$page');
}

/// Opens the phone's own app for this: dialler, WhatsApp, maps, mail, browser.
void go(String url) => PhoneKeys.open(url).catchError((_) {});

String say(ApiError e) => e.serviceDown ? tr('Cannot reach the server. Check your connection.', 'Tidak dapat sambung ke pelayan. Semak sambungan anda.') : e.message;

/// Digits for wa.me: a Malaysian number written with a leading 0 gets its 60. Null when it cannot be a phone number.
String? waNumber(String? phone) {
  final d = (phone ?? '').replaceAll(RegExp(r'\D'), '');
  final n = d.startsWith('0') ? '6$d' : d;
  return n.length >= 9 && n.length <= 15 ? n : null;
}

String ago(int minutes) => minutes < 60 ? tr('$minutes min', '$minutes min') : minutes < 2880 ? tr('${minutes ~/ 60} h', '${minutes ~/ 60} jam') : tr('${minutes ~/ 1440} days', '${minutes ~/ 1440} hari');

const _months = [['Jan', 'Jan'], ['Feb', 'Feb'], ['Mar', 'Mac'], ['Apr', 'Apr'], ['May', 'Mei'], ['Jun', 'Jun'], ['Jul', 'Jul'], ['Aug', 'Ogo'], ['Sep', 'Sep'], ['Oct', 'Okt'], ['Nov', 'Nov'], ['Dec', 'Dis']];
String day(DateTime d) => '${d.day} ${tr(_months[d.month - 1][0], _months[d.month - 1][1])}';
String iso(DateTime d) => d.toIso8601String().substring(0, 10);

/// A list from the server with its four states: loading, a problem with Try again, empty, and the rows. Pull down to load again.
class Feed extends StatefulWidget {
  const Feed({super.key, required this.desk, required this.path, required this.build, required this.empty});
  final Desk desk;
  final String path;
  final String empty;
  final List<Widget> Function(Map<String, dynamic> data, Future<void> Function() reload) build;
  @override
  State<Feed> createState() => _FeedState();
}

class _FeedState extends State<Feed> {
  late Map<String, dynamic>? _d = widget.desk.seen[widget.path];
  String _problem = '';

  @override
  void initState() { super.initState(); _load(); }

  @override
  void didUpdateWidget(Feed old) { super.didUpdateWidget(old); if (old.path != widget.path) { _d = widget.desk.seen[widget.path]; _load(); } }

  Future<void> _load() async {
    final path = widget.path;
    try {
      final d = await widget.desk.call(path);
      if (mounted && path == widget.path) setState(() { _d = d; _problem = ''; });
    } on ApiError catch (e) {
      if (mounted) setState(() => _problem = say(e));
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final rows = _d == null ? const <Widget>[] : widget.build(_d!, _load);
    return RefreshIndicator(onRefresh: _load, child: ListView(padding: const EdgeInsets.fromLTRB(16, 16, 16, 28), physics: const AlwaysScrollableScrollPhysics(), children: [
      if (_problem.isNotEmpty) Card(child: Padding(padding: const EdgeInsets.all(18), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Semantics(liveRegion: true, child: Text(_problem, style: TextStyle(color: t.colorScheme.error))),
        const SizedBox(height: 8),
        OutlinedButton(onPressed: _load, child: Text(tr('Try again', 'Cuba lagi'))),
      ])))
      else if (_d == null) Padding(padding: const EdgeInsets.only(top: 80), child: Center(child: CircularProgressIndicator(semanticsLabel: tr('Loading', 'Memuatkan'))))
      else if (rows.isEmpty) Padding(padding: const EdgeInsets.only(top: 60, left: 12, right: 12), child: Text(widget.empty, textAlign: TextAlign.center, style: t.textTheme.bodyLarge)),
      ...rows,
    ]));
  }
}

/// Runs one change: says what went wrong in a bar at the bottom, or what was done. True when it worked.
Future<bool> act(BuildContext context, Future<void> Function() f, {String? done}) async {
  final m = ScaffoldMessenger.of(context);
  try {
    await f();
    if (done != null) m.showSnackBar(SnackBar(content: Text(done)));
    return true;
  } on ApiError catch (e) {
    m.showSnackBar(SnackBar(content: Text(say(e))));
  } on PlatformException {
    m.showSnackBar(SnackBar(content: Text(tr('This phone could not do that.', 'Telefon ini tidak dapat melakukannya.'))));
  }
  return false;
}

/// Call, WhatsApp and e-mail, for what we have of the person.
List<Widget> reach(String? phone, [String? email]) => [
  if (waNumber(phone) != null) OutlinedButton.icon(onPressed: () => go('tel:${phone!.replaceAll(RegExp(r'[^\d+]'), '')}'), icon: const Icon(Icons.call_outlined), label: Text(tr('Call', 'Panggil'))),
  if (waNumber(phone) != null) OutlinedButton.icon(onPressed: () => go('https://wa.me/${waNumber(phone)}'), icon: const Icon(Icons.chat_outlined), label: const Text('WhatsApp')),
  if ((email ?? '').contains('@')) OutlinedButton.icon(onPressed: () => go('mailto:${Uri.encodeComponent(email!)}'), icon: const Icon(Icons.mail_outlined), label: Text(tr('E-mail', 'E-mel'))),
];

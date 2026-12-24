import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api.dart';
import 'keys.dart';
import 'main.dart';

/// "Needs you" from the website's Home, with the same words and order (web/src/Home.tsx). Shown after a fingerprint; the session lives in memory
/// only, and is forgotten when the app has been away for five minutes.
class Board extends StatefulWidget {
  const Board({super.key, required this.api, required this.onBusiness});
  final Api api;
  final void Function(String name) onBusiness;
  @override
  State<Board> createState() => _BoardState();
}

class _BoardState extends State<Board> with WidgetsBindingObserver {
  String? _token;
  Map<String, dynamic>? _d;
  String _problem = '', _who = '';
  bool _busy = false;
  DateTime? _left;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _timer = Timer.periodic(const Duration(minutes: 1), (_) { if (_left == null) _load(); });
    WidgetsBinding.instance.addPostFrameCallback((_) => _unlock());
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _timer?.cancel();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState s) {
    if (s == AppLifecycleState.paused) _left = DateTime.now();
    if (s != AppLifecycleState.resumed) return;
    final away = _left;
    _left = null;
    if (away != null && DateTime.now().difference(away).inMinutes >= 5) {
      setState(() { _token = null; _d = null; });
    } else {
      _load();
    }
  }

  Future<void> _unlock() async {
    if (_busy) return;
    setState(() { _busy = true; _problem = ''; });
    try {
      _token = await widget.api.signIn(title: tr('Sign in to LARIS', 'Log masuk ke LARIS'), subtitle: Uri.parse(widget.api.server).host);
      await _load();
    } on PlatformException catch (e) {
      if (e.code != 'cancelled') _problem = tr('Could not confirm. Try again.', 'Tidak dapat mengesahkan. Cuba lagi.');
    } on ApiError catch (e) {
      _problem = e.serviceDown ? tr('Cannot reach the server. Check your connection.', 'Tidak dapat sambung ke pelayan. Semak sambungan anda.') : e.message;
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _load() async {
    final token = _token;
    if (token == null) return;
    try {
      final me = await widget.api.get('/api/me', token);
      final d = await widget.api.get('/api/dashboard', token);
      if (!mounted || _token != token) return;
      if (me['language'] is String && me['language'] != accountLanguage) {
        accountLanguage = me['language'] as String;
        unawaited(SharedPreferences.getInstance().then((p) => p.setString('language', accountLanguage)));
      }
      setState(() { _who = '${me['name'] ?? ''}'; _d = d; _problem = ''; });
      widget.onBusiness('${(me['org'] as Map?)?['name'] ?? 'LARIS'}');
    } on ApiError catch (e) {
      if (!mounted) return;
      setState(() {
        if (e.status == 401) { _token = null; _d = null; }
        _problem = e.status == 401 ? '' : e.serviceDown ? tr('Cannot reach the server. Check your connection.', 'Tidak dapat sambung ke pelayan. Semak sambungan anda.') : e.message;
      });
    }
  }

  void _open(String page) => PhoneKeys.open('${widget.api.server}/#/$page').catchError((_) {});

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final d = _d;
    if (d == null) {
      return Card(child: Padding(padding: const EdgeInsets.all(18), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text(tr('Your business', 'Perniagaan anda'), style: t.textTheme.titleMedium),
        const SizedBox(height: 4),
        Text(_problem.isNotEmpty ? _problem : tr('Confirm it is you to see what needs you today.', 'Sahkan ini anda untuk melihat apa yang perlukan anda hari ini.'), style: _problem.isNotEmpty ? TextStyle(color: t.colorScheme.error) : null),
        const SizedBox(height: 12),
        FilledButton.icon(onPressed: _busy ? null : _unlock, icon: const Icon(Icons.fingerprint), label: Text(_busy ? tr('Signing in...', 'Sedang log masuk...') : tr('Unlock', 'Buka kunci'))),
      ])));
    }
    final items = needsYou(d);
    return Card(child: Padding(padding: const EdgeInsets.symmetric(vertical: 14), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Padding(padding: const EdgeInsets.symmetric(horizontal: 18), child: Text(tr('Needs you', 'Perlukan anda'), style: t.textTheme.titleMedium)),
      if (_problem.isNotEmpty) Padding(padding: const EdgeInsets.fromLTRB(18, 6, 18, 0), child: Text(_problem, style: TextStyle(color: t.colorScheme.error))),
      if (items.isEmpty) Padding(padding: const EdgeInsets.fromLTRB(18, 8, 18, 4), child: Text(tr('All clear. Nothing needs you right now.', 'Semua jelas. Tiada yang perlukan anda sekarang.'))),
      for (final i in items)
        ListTile(
          leading: Text('${i.n}', style: t.textTheme.headlineSmall?.copyWith(color: t.colorScheme.primary, fontFeatures: const [FontFeature.tabularFigures()])),
          title: Text(i.text),
          trailing: const Icon(Icons.open_in_new, size: 20),
          onTap: () => _open(i.page),
        ),
      const Divider(height: 20),
      Padding(padding: const EdgeInsets.symmetric(horizontal: 18), child: Row(children: [
        Expanded(child: Text(tr('Signed in as $_who', 'Log masuk sebagai $_who'), style: t.textTheme.bodySmall)),
        TextButton(onPressed: () => _open(''), child: Text(tr('Open LARIS', 'Buka LARIS'))),
      ])),
    ])));
  }
}

List<({int n, String text, String page})> needsYou(Map<String, dynamic> d) {
  int n(String k) => d[k] is List ? (d[k] as List).length : (d[k] as num?)?.toInt() ?? 0;
  return [
    (n: n('needs_review'), text: tr('quotes to review', 'sebut harga untuk disemak'), page: 'tracker/review'),
    (n: n('customer_replies'), text: tr('customer replies to record', 'balasan pelanggan untuk direkod'), page: 'tracker'),
    (n: n('followups_pending'), text: tr('quotes waiting for a reply', 'sebut harga menunggu balasan'), page: 'followups'),
    (n: n('jobs_overdue'), text: tr('jobs are overdue', 'kerja lewat tempoh'), page: 'jobs?overdue'),
    (n: n('readiness_open'), text: tr('JS-SEZ readiness checks still open', 'semakan kesediaan JS-SEZ belum selesai'), page: 'readiness'),
  ].where((i) => i.n > 0).take(3).toList();
}

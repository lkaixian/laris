import 'dart:async';
import 'dart:ui' as ui;

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api.dart';
import 'board.dart';
import 'customers.dart';
import 'deliveries.dart';
import 'desk.dart';
import 'jobs.dart';
import 'keys.dart';
import 'start.dart';

/// The language kept with the person's account (they pick it on the website or the desktop app); empty until they have signed in here.
String accountLanguage = '';

/// English or Malay, by the account's language, else the phone's.
String tr(String en, String ms) => (accountLanguage.isEmpty ? ui.PlatformDispatcher.instance.locale.languageCode : accountLanguage) == 'ms' ? ms : en;

const defaultServer = String.fromEnvironment('LARIS_SERVER', defaultValue: 'https://laris.larmkx.com');
/// True when this build has the Firebase project's google-services.json.
bool pushReady = false;
String phoneName = '';

const green = Color(0xFF00563F); // the LARIS logo's dark green (DESIGN.md)

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  try {
    await Firebase.initializeApp(); // fails without google-services.json: then there is no push and the app looks every 3 seconds
    pushReady = true;
  } catch (_) {}
  try {
    final p = await PhoneKeys.phone();
    phoneName = p.name;
    Api.phone = p.id;
    if (p.model.isNotEmpty) Api.agent = 'LARIS-Android (${p.model})';
  } on PlatformException catch (_) {} // only a label
  final prefs = await SharedPreferences.getInstance();
  accountLanguage = prefs.getString('language') ?? '';
  runApp(LarisApp(prefs));
}

class LarisApp extends StatelessWidget {
  const LarisApp(this.prefs, {super.key});
  final SharedPreferences prefs;

  @override
  Widget build(BuildContext context) {
    // The desktop app's colours (desktop/src/theme.rs), so the same business looks the same on both.
    ThemeData theme(Brightness b) {
      final s = ColorScheme.fromSeed(seedColor: green, brightness: b);
      final c = b == Brightness.light
          ? s.copyWith(primary: const Color(0xFF0B6B4A), surface: const Color(0xFFF5F6F8), onSurface: const Color(0xFF101114), surfaceContainerLow: Colors.white)
          : s.copyWith(primary: const Color(0xFF4FC793), onPrimary: const Color(0xFF08130E), surface: const Color(0xFF18191A), onSurface: const Color(0xFFE4E6EB), surfaceContainerLow: const Color(0xFF242526));
      return ThemeData(colorScheme: c, useMaterial3: true, cardTheme: const CardThemeData(margin: EdgeInsets.only(bottom: 14)));
    }
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: 'LARIS',
      theme: theme(Brightness.light),
      darkTheme: theme(Brightness.dark),
      home: Root(prefs),
    );
  }
}

class Root extends StatefulWidget {
  const Root(this.prefs, {super.key});
  final SharedPreferences prefs;
  @override
  State<Root> createState() => _RootState();
}

class _RootState extends State<Root> {
  SharedPreferences get _p => widget.prefs;
  String _message = '';
  bool _joining = false;

  @override
  void initState() {
    super.initState();
    PhoneKeys.onLink(_link);
    _link();
  }

  /// The website's Connect page came back with a one-time code: only good for this phone's key, and only when this app asked.
  Future<void> _link() async {
    String? code;
    try { code = await PhoneKeys.takeLink(); } on MissingPluginException catch (_) {}
    final server = _p.getString('pending');
    if (code == null || server == null || _joining || !mounted) return;
    setState(() { _joining = true; _message = ''; });
    final (title, sub) = (tr('Connect this phone', 'Sambungkan telefon ini'), tr('Confirm it is you', 'Sahkan ini anda'));
    final (oldServer, oldDevice) = (_p.getString('server'), _p.getString('device'));
    try {
      final id = await Api(server).pair(code, phoneName.isEmpty ? 'Phone' : phoneName, title: title, subtitle: sub);
      if (oldServer == server && oldDevice != null) {
        try {
          await Api(server, oldDevice).leave(title: title, subtitle: sub); // was paired to approve only: this replaces it
        } on ApiError catch (e) {
          if (e.code == 'last_phone') { // the older pairing guards another person's account: keep that one
            await Api(server, id).leave(title: title, subtitle: sub);
            rethrow;
          }
        }
      }
      await _p.remove('pending');
      await _paired(server, id, signsIn: true);
    } on PlatformException catch (e) {
      _message = e.code == 'cancelled' ? tr('That was cancelled. Sign in again.', 'Dibatalkan. Log masuk semula.') : needsLock();
    } on ApiError catch (e) {
      _message = e.message;
    } finally {
      if (mounted) setState(() => _joining = false);
    }
  }

  Future<void> _paired(String server, String device, {bool signsIn = false}) async {
    await _p.setString('server', server);
    await _p.setString('device', device);
    await _p.setBool('signs_in', signsIn);
    if (mounted) setState(() => _message = '');
  }

  Future<void> _unpair() async {
    await PhoneKeys.reset();
    accountLanguage = '';
    for (final k in ['server', 'device', 'signs_in', 'pending', 'language']) { await _p.remove(k); }
    if (mounted) setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    if (_joining) return Scaffold(body: Center(child: Column(mainAxisSize: MainAxisSize.min, children: [const CircularProgressIndicator(), const SizedBox(height: 16), Text(tr('Connecting this phone...', 'Menyambungkan telefon ini...'))])));
    final (s, d) = (_p.getString('server'), _p.getString('device'));
    if (s == null || d == null) return StartPage(prefs: _p, onPaired: _paired, message: _message);
    return WaitingPage(key: ValueKey(d), api: Api(s, d), signsIn: _p.getBool('signs_in') ?? false, message: _message, onConnect: () => startConnect(_p, s), onUnpair: _unpair);
  }
}

// ------------------------------------------------------------------ pairing

class PairPage extends StatefulWidget {
  const PairPage({super.key, required this.onPaired, this.server = defaultServer});
  final String server;
  final Future<void> Function(String server, String device) onPaired;
  @override
  State<PairPage> createState() => _PairPageState();
}

class _PairPageState extends State<PairPage> {
  late final _server = TextEditingController(text: widget.server);
  final _code = TextEditingController();
  final _name = TextEditingController(text: phoneName.isEmpty ? tr('My phone', 'Telefon saya') : phoneName);
  String _error = '';
  bool _busy = false;

  Future<void> _pair() async {
    final server = cleanServer(_server.text);
    final code = _code.text.replaceAll(RegExp(r'\s'), '');
    if (server == null) return setState(() => _error = tr('Type the server address, starting with https://', 'Taip alamat pelayan, bermula dengan https://'));
    if (!RegExp(r'^\d{9}$').hasMatch(code)) return setState(() => _error = tr('The code has 9 digits.', 'Kod itu 9 digit.'));
    setState(() { _busy = true; _error = ''; });
    try {
      final id = await Api(server).pair(code, _name.text.trim().isEmpty ? 'Phone' : _name.text.trim(),
          title: tr('Pair this phone', 'Pasangkan telefon ini'), subtitle: tr('Confirm it is you', 'Sahkan ini anda'));
      await widget.onPaired(server, id);
      if (mounted) Navigator.of(context).pop();
    } on PlatformException catch (e) {
      setState(() => _error = e.code == 'cancelled' ? tr('Pairing was cancelled.', 'Pemasangan dibatalkan.') : needsLock());
    } on ApiError catch (e) {
      setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(tr('Pairing code', 'Kod pemasangan'))),
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.all(20), children: [
          Text(tr('Pair this phone', 'Pasangkan telefon ini'), style: t.textTheme.headlineSmall),
          const SizedBox(height: 8),
          Text(tr('A paired phone approves sign-ins. To also sign in here, go back and use Sign in. On the LARIS website open Account, Two-step sign-in, Approve sign-ins on your phone, and choose Pair a phone. Type the code it shows here.',
              'Telefon berpasangan meluluskan log masuk. Untuk log masuk di sini juga, kembali dan guna Log masuk. Di laman web LARIS buka Akaun, Log masuk dua langkah, Luluskan log masuk pada telefon anda, dan pilih Pasangkan telefon. Taip kod yang dipaparkan di sini.')),
          const SizedBox(height: 20),
          TextField(controller: _server, keyboardType: TextInputType.url, autocorrect: false, decoration: InputDecoration(labelText: tr('Server', 'Pelayan'), border: const OutlineInputBorder())),
          const SizedBox(height: 14),
          TextField(
            controller: _code,
            keyboardType: TextInputType.number,
            inputFormatters: [FilteringTextInputFormatter.allow(RegExp(r'[0-9 ]')), LengthLimitingTextInputFormatter(11)],
            style: const TextStyle(fontSize: 24, letterSpacing: 4),
            decoration: InputDecoration(labelText: tr('Pairing code (9 digits)', 'Kod pemasangan (9 digit)'), border: const OutlineInputBorder()),
          ),
          const SizedBox(height: 14),
          TextField(controller: _name, inputFormatters: [LengthLimitingTextInputFormatter(60)], decoration: InputDecoration(labelText: tr('Name for this phone', 'Nama untuk telefon ini'), border: const OutlineInputBorder())),
          if (_error.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 14), child: Text(_error, style: TextStyle(color: t.colorScheme.error), semanticsLabel: _error)),
          const SizedBox(height: 20),
          FilledButton(onPressed: _busy ? null : _pair, child: Padding(padding: const EdgeInsets.all(8), child: Text(_busy ? tr('Pairing...', 'Memasangkan...') : tr('Pair this phone', 'Pasangkan telefon ini')))),
          const SizedBox(height: 20),
          SelectableText(tr('Help: open $defaultServer/#/support/android in a browser. Something wrong: $defaultServer/#/report?app=android', 'Bantuan: buka $defaultServer/#/support/android dalam pelayar. Ada masalah: $defaultServer/#/report?app=android'), style: t.textTheme.bodySmall),
        ]),
      ),
    );
  }
}

// ------------------------------------------------------------------ waiting sign-ins

class WaitingPage extends StatefulWidget {
  const WaitingPage({super.key, required this.api, required this.onUnpair, required this.onConnect, this.signsIn = false, this.message = ''});
  final Api api;
  final bool signsIn;
  final String message;
  final Future<String?> Function() onConnect;
  final Future<void> Function() onUnpair;
  @override
  State<WaitingPage> createState() => _WaitingPageState();
}

class _WaitingPageState extends State<WaitingPage> with WidgetsBindingObserver {
  List<Challenge> _list = [];
  String _problem = '';
  bool _down = false; // the server is not answering (no network, proxy 502/504, or LARIS's own 503)
  bool _loaded = false, _busy = false, _looking = false;
  late final Desk? _desk = widget.signsIn ? Desk(widget.api) : null;
  String _tab = 'home';
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _start();
    if (_desk == null) { _push(); return; }
    _desk.addListener(_changed);
    WidgetsBinding.instance.addPostFrameCallback((_) => _desk.unlock());
  }

  StreamSubscription<RemoteMessage>? _onPush;
  StreamSubscription<RemoteMessage>? _onOpened;
  StreamSubscription<String>? _onToken;

  void _changed() {
    if (!mounted) return;
    setState(() {});
    // locked: a customer's page left open goes too, or it would stay readable
    if (!_desk!.open && !_desk.busy) Navigator.of(context).popUntil((r) => r.isFirst);
    if (_desk.open) _push();
  }

  /// Asks to show notifications, tells the server this phone's push address, and looks at once when a push arrives while the app is open.
  /// With a business to unlock, only after that: Android's question about notifications would close the fingerprint prompt.
  Future<void> _push() async {
    if (!pushReady || _onPush != null) return;
    try {
      final m = FirebaseMessaging.instance;
      await m.requestPermission();
      // The registration-token calls are marked deprecated in favour of installation ids, which are off by default and need a different send
      // address (src/fcm.py sends to a token). They still work on Android; move both together.
      // ignore: deprecated_member_use
      final token = await m.getToken();
      if (token != null) await widget.api.registerPush(token);
      // ignore: deprecated_member_use
      _onToken = m.onTokenRefresh.listen((t) => widget.api.registerPush(t).catchError((_) {}));
      _onPush = FirebaseMessaging.onMessage.listen((_) => _look());
      _onOpened = FirebaseMessaging.onMessageOpenedApp.listen((_) => _start());
    } catch (_) {} // push is a convenience: the 3 second look keeps working
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _timer?.cancel();
    _desk?.dispose();
    _onPush?.cancel();
    _onOpened?.cancel();
    _onToken?.cancel();
    super.dispose();
  }

  // Looks every 3 seconds while the app is open; nothing runs in the background.
  void _start() {
    _timer?.cancel();
    _look();
    _timer = Timer.periodic(const Duration(seconds: 3), (_) => _look());
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState s) {
    if (s == AppLifecycleState.paused || s == AppLifecycleState.resumed) _desk?.away(s == AppLifecycleState.paused);
    if (s == AppLifecycleState.resumed) {
      _start();
    } else {
      _timer?.cancel();
    }
  }

  Future<void> _look() async {
    if (_busy || _looking) return;
    _looking = true;
    try {
      final l = await widget.api.waiting();
      if (mounted) setState(() { if (l.isNotEmpty && _list.isEmpty) _tab = 'home'; _list = l; _problem = ''; _down = false; _loaded = true; });
    } on ApiError catch (e) {
      if (!mounted) return;
      if (e.code == 'bad_device') {
        // the phone was removed on the website
        _timer?.cancel();
        await widget.onUnpair();
      } else {
        setState(() {
          _down = e.serviceDown || e.serviceUnavailable;
          _problem = e.serviceDown ? tr('Cannot reach the server. Check your connection.', 'Tidak dapat sambung ke pelayan. Semak sambungan anda.') : e.message;
          _loaded = true;
        });
      }
    } on PlatformException {
      if (mounted) {
        setState(() {
          _problem = tr('This phone\'s keys are not available. Unpair and pair again.', 'Kunci telefon ini tidak tersedia. Nyahpasang dan pasangkan semula.');
          _loaded = true;
        });
      }
    } finally {
      _looking = false;
    }
  }

  Future<void> _answer(Challenge c, int choice, bool approve) async {
    setState(() => _busy = true);
    final m = ScaffoldMessenger.of(context);
    try {
      final ok = await widget.api.answer(c.id, choice, approve,
          title: approve ? tr('Approve this sign-in', 'Luluskan log masuk ini') : tr('Refuse this sign-in', 'Tolak log masuk ini'), subtitle: tr('Confirm it is you', 'Sahkan ini anda'));
      m.showSnackBar(SnackBar(content: Text(ok ? tr('Approved. You can go back to the computer.', 'Diluluskan. Anda boleh kembali ke komputer.') : tr('Refused.', 'Ditolak.'))));
    } on PlatformException catch (e) {
      if (e.code != 'cancelled') m.showSnackBar(SnackBar(content: Text(tr('Could not confirm. Try again.', 'Tidak dapat mengesahkan. Cuba lagi.'))));
    } on ApiError catch (e) {
      m.showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _busy = false);
      unawaited(_look());
    }
  }

  Future<void> _confirmUnpair() async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (c) => AlertDialog(
        title: Text(tr('Take this phone off your account?', 'Keluarkan telefon ini daripada akaun anda?')),
        content: Text(tr('It is signed out and can no longer approve sign-ins. You can connect it again any time.', 'Ia dilog keluar dan tidak lagi boleh meluluskan log masuk. Anda boleh menyambungnya semula bila-bila masa.')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c, false), child: Text(tr('Cancel', 'Batal'))),
          TextButton(onPressed: () => Navigator.pop(c, true), child: Text(tr('Remove', 'Keluarkan'))),
        ],
      ),
    );
    if (yes != true || !mounted) return;
    final m = ScaffoldMessenger.of(context);
    try {
      await widget.api.leave(title: tr('Remove this phone', 'Keluarkan telefon ini'), subtitle: tr('Confirm it is you', 'Sahkan ini anda'));
      await widget.onUnpair();
    } on PlatformException catch (e) {
      if (e.code != 'cancelled') await widget.onUnpair(); // its keys are gone: nothing left here to sign with
    } on ApiError catch (e) {
      if (e.code == 'bad_device') return widget.onUnpair();
      m.showSnackBar(SnackBar(content: Text(e.status == 404 && e.code != 'last_phone' ? tr('This server is older. Remove the phone on the website, under Account.', 'Pelayan ini lebih lama. Keluarkan telefon di laman web, di bawah Akaun.') : e.message)));
    }
  }

  Future<void> _connect() async {
    final m = ScaffoldMessenger.of(context);
    final e = await widget.onConnect();
    if (e != null) m.showSnackBar(SnackBar(content: Text(e)));
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final gone = tr('Cannot reach the server. Check your connection.', 'Tidak dapat sambung ke pelayan. Semak sambungan anda.');
    final d = _desk;
    final tabs = [
      (id: 'home', icon: Icons.home_outlined, name: tr('Home', 'Utama')),
      if (d != null && d.open) ...[
        if (d.hasCustomers) (id: 'customers', icon: Icons.forum_outlined, name: tr('Customers', 'Pelanggan')),
        if (d.hasJobs) (id: 'jobs', icon: Icons.work_outline, name: tr('Jobs', 'Kerja')),
        if (d.hasDeliveries) (id: 'deliveries', icon: Icons.local_shipping_outlined, name: tr('Deliveries', 'Hantar')),
      ],
    ];
    final tab = tabs.any((x) => x.id == _tab) ? _tab : 'home';
    return Scaffold(
      appBar: AppBar(
        leading: Padding(padding: const EdgeInsets.all(12), child: Image.asset('assets/laris-mark.png', excludeFromSemantics: true)),
        title: Text('${(_desk?.me?['org'] as Map?)?['name'] ?? 'LARIS'}', overflow: TextOverflow.ellipsis),
        actions: [PopupMenuButton<String>(onSelected: (_) => _confirmUnpair(), itemBuilder: (_) => [PopupMenuItem(value: 'unpair', child: Text(tr('Remove this phone', 'Keluarkan telefon ini')))])],
      ),
      bottomNavigationBar: tabs.length < 2 ? null : NavigationBar(
        selectedIndex: tabs.indexWhere((x) => x.id == tab),
        onDestinationSelected: (i) => setState(() => _tab = tabs[i].id),
        destinations: [for (final x in tabs) NavigationDestination(
          icon: Badge(isLabelVisible: x.id == 'customers' && _desk!.waiting > 0, label: Text('${_desk?.waiting}'), child: Icon(x.icon)), label: x.name)],
      ),
      body: SafeArea(
        child: tab != 'home'
            ? switch (tab) { 'customers' => CustomersTab(desk: _desk!), 'jobs' => JobsTab(desk: _desk!), _ => DeliveriesTab(desk: _desk!) }
            : _down && _list.isEmpty && _loaded
            ? _DownView(unavailable: _problem != gone, onRetry: _look)
            : ListView(padding: const EdgeInsets.all(16), children: [
                if (widget.message.isNotEmpty || _problem.isNotEmpty) Padding(padding: const EdgeInsets.only(bottom: 14), child: Semantics(liveRegion: true, child: Text(_problem.isNotEmpty ? _problem : widget.message, style: TextStyle(color: t.colorScheme.error)))),
                for (final c in _list) SignInCard(key: ValueKey(c.id), c: c, busy: _busy, onAnswer: (n, yes) => _answer(c, n, yes)),
                if (_desk != null) _desk.open ? Board(desk: _desk, onTab: (t) => setState(() => _tab = t)) : UnlockCard(desk: _desk)
                else Card(child: Padding(padding: const EdgeInsets.all(18), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Text(tr('See your business here too', 'Lihat perniagaan anda di sini juga'), style: t.textTheme.titleMedium),
                  const SizedBox(height: 4),
                  Text(tr('This phone only approves sign-ins now. Sign in to see your customers, jobs and deliveries.', 'Telefon ini hanya meluluskan log masuk sekarang. Log masuk untuk melihat pelanggan, kerja dan penghantaran anda.')),
                  const SizedBox(height: 12),
                  FilledButton(onPressed: _connect, child: Text(tr('Sign in', 'Log masuk'))),
                ]))),
                if (_list.isEmpty) ListTile(
                  leading: _loaded ? Icon(Icons.verified_user_outlined, color: t.colorScheme.primary) : const SizedBox(width: 24, height: 24, child: CircularProgressIndicator(strokeWidth: 2)),
                  title: Text(_loaded ? tr('No sign-in is waiting', 'Tiada log masuk menunggu') : tr('Looking for sign-ins', 'Mencari log masuk')),
                  subtitle: Text(tr('When you sign in to LARIS on a computer, the request appears here. Keep this app open.', 'Apabila anda log masuk ke LARIS pada komputer, permintaan akan muncul di sini. Biarkan aplikasi ini terbuka.')),
                ),
              ]),
      ),
    );
  }
}

/// One waiting sign-in. The person types the number from the computer: with buttons to choose from, one tap in three is a lucky guess.
class SignInCard extends StatefulWidget {
  const SignInCard({super.key, required this.c, required this.busy, required this.onAnswer});
  final Challenge c;
  final bool busy;
  final void Function(int number, bool approve) onAnswer;
  @override
  State<SignInCard> createState() => _SignInCardState();
}

class _SignInCardState extends State<SignInCard> {
  final _number = TextEditingController();

  @override
  void dispose() {
    _number.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final (c, n) = (widget.c, int.tryParse(_number.text));
    final ready = !widget.busy && n != null && _number.text.length == 2;
    return Card(
      margin: const EdgeInsets.only(bottom: 14),
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(tr('Someone is signing in', 'Seseorang sedang log masuk'), style: t.textTheme.titleLarge),
          const SizedBox(height: 4),
          Text(tr('From ${c.ip}', 'Dari ${c.ip}')),
          if (c.agent.isNotEmpty) Text(c.agent, maxLines: 2, overflow: TextOverflow.ellipsis, style: t.textTheme.bodySmall),
          const SizedBox(height: 14),
          TextField(
            controller: _number,
            keyboardType: TextInputType.number,
            inputFormatters: [FilteringTextInputFormatter.digitsOnly, LengthLimitingTextInputFormatter(2)],
            textAlign: TextAlign.center,
            style: const TextStyle(fontSize: 32, fontWeight: FontWeight.w600, letterSpacing: 6),
            decoration: InputDecoration(labelText: tr('The number on the sign-in screen', 'Nombor pada skrin log masuk'), border: const OutlineInputBorder()),
            onChanged: (_) => setState(() {}),
            onSubmitted: (_) { if (ready) widget.onAnswer(n, true); },
          ),
          const SizedBox(height: 12),
          FilledButton(onPressed: ready ? () => widget.onAnswer(n, true) : null, child: Padding(padding: const EdgeInsets.all(8), child: Text(tr('Approve', 'Luluskan')))),
          const SizedBox(height: 6),
          TextButton(onPressed: widget.busy ? null : () => widget.onAnswer(0, false), child: Text(tr('No, it was not me', 'Tidak, bukan saya'))),
        ]),
      ),
    );
  }
}

/// Full page when the list cannot be read and there is nothing else to show. The app looks again every 3 seconds by itself.
class _DownView extends StatelessWidget {
  const _DownView({required this.unavailable, required this.onRetry});
  final bool unavailable;
  final Future<void> Function() onRetry;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(28),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          Icon(Icons.cloud_off_outlined, size: 56, color: t.colorScheme.error),
          const SizedBox(height: 14),
          Semantics(
            liveRegion: true,
            child: Text(unavailable ? tr('LARIS cannot do this right now', 'LARIS tidak dapat melakukannya sekarang') : tr('Cannot reach LARIS', 'Tidak dapat sambung ke LARIS'), style: t.textTheme.titleLarge, textAlign: TextAlign.center),
          ),
          const SizedBox(height: 8),
          Text(
            unavailable
                ? tr('The server says a part it needs, such as the database, is not available. Nothing is lost.', 'Pelayan memaklumkan satu bahagian yang diperlukan, seperti pangkalan data, tidak tersedia. Tiada apa yang hilang.')
                : tr('This phone got no answer. Check your internet connection. If other apps work, the LARIS server may be restarting: that usually takes a minute or two.',
                    'Telefon ini tidak mendapat jawapan. Semak sambungan internet anda. Jika aplikasi lain berfungsi, pelayan LARIS mungkin sedang dimulakan semula: ini biasanya mengambil seminit dua.'),
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 6),
          Text(tr('This app looks again every few seconds by itself.', 'Aplikasi ini mencuba semula sendiri setiap beberapa saat.'), style: t.textTheme.bodySmall, textAlign: TextAlign.center),
          const SizedBox(height: 18),
          FilledButton(onPressed: onRetry, child: Text(tr('Try again now', 'Cuba lagi sekarang'))),
        ]),
      ),
    );
  }
}

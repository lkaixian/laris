import 'dart:async';
import 'dart:ui' as ui;

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api.dart';
import 'keys.dart';

/// English or Malay, by the phone's language.
String tr(String en, String ms) => ui.PlatformDispatcher.instance.locale.languageCode == 'ms' ? ms : en;

const defaultServer = 'https://laris.larmkx.com';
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
    if (p.model.isNotEmpty) Api.agent = 'LARIS-Android (${p.model})';
  } on PlatformException catch (_) {} // only a label
  final prefs = await SharedPreferences.getInstance();
  runApp(LarisApp(prefs));
}

class LarisApp extends StatelessWidget {
  const LarisApp(this.prefs, {super.key});
  final SharedPreferences prefs;

  @override
  Widget build(BuildContext context) {
    ThemeData theme(Brightness b) => ThemeData(colorScheme: ColorScheme.fromSeed(seedColor: green, brightness: b), useMaterial3: true);
    return MaterialApp(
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
  String? get _server => widget.prefs.getString('server');
  String? get _device => widget.prefs.getString('device');

  Future<void> _paired(String server, String device) async {
    await widget.prefs.setString('server', server);
    await widget.prefs.setString('device', device);
    setState(() {});
  }

  Future<void> _unpair() async {
    await PhoneKeys.reset();
    await widget.prefs.remove('server');
    await widget.prefs.remove('device');
    setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    final (s, d) = (_server, _device);
    if (s == null || d == null) return PairPage(onPaired: _paired);
    return WaitingPage(api: Api(s, d), onUnpair: _unpair);
  }
}

// ------------------------------------------------------------------ pairing

class PairPage extends StatefulWidget {
  const PairPage({super.key, required this.onPaired});
  final Future<void> Function(String server, String device) onPaired;
  @override
  State<PairPage> createState() => _PairPageState();
}

class _PairPageState extends State<PairPage> {
  final _server = TextEditingController(text: defaultServer);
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
    } on PlatformException catch (e) {
      setState(() => _error = e.code == 'cancelled' ? tr('Pairing was cancelled.', 'Pemasangan dibatalkan.') : tr('This phone needs a screen lock (PIN, pattern or fingerprint) before it can be paired.', 'Telefon ini perlu kunci skrin (PIN, corak atau cap jari) sebelum boleh dipasangkan.'));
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
      appBar: AppBar(title: const Text('LARIS')),
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.all(20), children: [
          Text(tr('Pair this phone', 'Pasangkan telefon ini'), style: t.textTheme.headlineSmall),
          const SizedBox(height: 8),
          Text(tr('On the LARIS website open Account, Two-step sign-in, Approve sign-ins on your phone, and choose Pair a phone. Type the code it shows here.',
              'Di laman web LARIS buka Akaun, Log masuk dua langkah, Luluskan log masuk pada telefon anda, dan pilih Pasangkan telefon. Taip kod yang dipaparkan di sini.')),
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
  const WaitingPage({super.key, required this.api, required this.onUnpair});
  final Api api;
  final Future<void> Function() onUnpair;
  @override
  State<WaitingPage> createState() => _WaitingPageState();
}

class _WaitingPageState extends State<WaitingPage> with WidgetsBindingObserver {
  List<Challenge> _list = [];
  String _problem = '';
  bool _down = false; // the server is not answering (no network, proxy 502/504, or LARIS's own 503)
  bool _loaded = false, _busy = false, _looking = false;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _start();
    _push();
  }

  StreamSubscription<RemoteMessage>? _onPush;
  StreamSubscription<RemoteMessage>? _onOpened;
  StreamSubscription<String>? _onToken;

  /// Asks to show notifications, tells the server this phone's push address, and looks at once when a push arrives while the app is open.
  Future<void> _push() async {
    if (!pushReady) return;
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
      if (mounted) setState(() { _list = l; _problem = ''; _down = false; _loaded = true; });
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
        title: Text(tr('Unpair this phone?', 'Nyahpasang telefon ini?')),
        content: Text(tr('Sign-ins will no longer be approved here. Remove it on the website too, or switch phone approval off there, or you could be locked out.',
            'Log masuk tidak lagi diluluskan di sini. Buangnya di laman web juga, atau matikan kelulusan telefon di sana, kalau tidak anda mungkin tidak dapat masuk.')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c, false), child: Text(tr('Cancel', 'Batal'))),
          TextButton(onPressed: () => Navigator.pop(c, true), child: Text(tr('Unpair', 'Nyahpasang'))),
        ],
      ),
    );
    if (yes == true) await widget.onUnpair();
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('LARIS'), actions: [
        PopupMenuButton<String>(onSelected: (_) => _confirmUnpair(), itemBuilder: (_) => [PopupMenuItem(value: 'unpair', child: Text(tr('Unpair this phone', 'Nyahpasang telefon ini')))]),
      ]),
      body: SafeArea(
        child: Column(children: [
          if (_problem.isNotEmpty && !(_down && _list.isEmpty)) MaterialBanner(content: Text(_problem), actions: const [SizedBox.shrink()], backgroundColor: t.colorScheme.errorContainer),
          Expanded(
            child: !_loaded
                ? const Center(child: CircularProgressIndicator())
                : _down && _list.isEmpty
                    ? _DownView(unavailable: _problem != tr('Cannot reach the server. Check your connection.', 'Tidak dapat sambung ke pelayan. Semak sambungan anda.'), onRetry: _look)
                    : _list.isEmpty
                    ? Center(
                        child: Padding(
                          padding: const EdgeInsets.all(28),
                          child: Column(mainAxisSize: MainAxisSize.min, children: [
                            Icon(Icons.verified_user_outlined, size: 56, color: t.colorScheme.primary),
                            const SizedBox(height: 14),
                            Text(tr('No sign-in is waiting', 'Tiada log masuk menunggu'), style: t.textTheme.titleLarge),
                            const SizedBox(height: 6),
                            Text(tr('When you sign in to LARIS on a computer, the request appears here. Keep this app open.', 'Apabila anda log masuk ke LARIS pada komputer, permintaan akan muncul di sini. Biarkan aplikasi ini terbuka.'), textAlign: TextAlign.center),
                          ]),
                        ),
                      )
                    : ListView(padding: const EdgeInsets.all(16), children: [for (final c in _list) SignInCard(key: ValueKey(c.id), c: c, busy: _busy, onAnswer: (n, yes) => _answer(c, n, yes))]),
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

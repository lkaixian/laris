import 'dart:async';
import 'dart:io' show Platform;
import 'dart:ui' as ui;

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'accounts.dart';
import 'api.dart';
import 'board.dart';
import 'customers.dart';
import 'deliveries.dart';
import 'desk.dart';
import 'jobs.dart';
import 'keys.dart';
import 'safety.dart';
import 'scan.dart';
import 'start.dart';

/// The language kept with the person's account (they pick it on the website or the desktop app); empty until they have signed in here.
String accountLanguage = '';

/// The four languages of the website, by the account's language, else the phone's. Every sentence is given in all four, so none can be forgotten.
String tr(String en, String ms, String zh, String ta) => switch (accountLanguage.isEmpty ? ui.PlatformDispatcher.instance.locale.languageCode : accountLanguage) { 'ms' => ms, 'zh' => zh, 'ta' => ta, _ => en };

const defaultServer = String.fromEnvironment('LARIS_SERVER', defaultValue: 'https://larisniaga.com');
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
    if (p.model.isNotEmpty) Api.agent = '${Platform.isIOS ? 'LARIS-iOS' : 'LARIS-Android'} (${p.model})';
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
      builder: (_, page) => PhoneGuard(child: page!),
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
  late final _accounts = Accounts(_p);
  String _message = '';
  bool _joining = false;
  bool _looking = true; // was the app opened by a QR code? Until that is known nothing asks for a fingerprint
  Widget? _over; // what a QR code opened, in place of the board: the board would ask for a fingerprint of its own underneath

  @override
  void initState() {
    super.initState();
    _accounts.all; // reads them, and with them which keys belong to which server, before any key is used
    PhoneKeys.onLink(_arrived);
    _arrived().whenComplete(() { if (mounted) setState(() => _looking = false); });
  }

  Future<void> _arrived() async {
    await _link();
    Map<String, String>? m;
    try { m = await PhoneKeys.takeScan(); } on MissingPluginException catch (_) {}
    if (m == null || !mounted) return;
    final s = Scan.read(m);
    Navigator.of(context).popUntil((r) => r.isFirst);
    final able = s == null ? <Account>[] : _able(s);
    final asks = s != null && (s.signIn != null || s.shop != null);
    final key = UniqueKey(); // a second scan starts over
    setState(() => _over = s?.pair != null
        ? PairPage(key: key, server: s!.server, code: s.pair!, onPaired: _paired, onBack: _back)
        : asks && able.isNotEmpty
            ? ScanPage(key: key, scan: s, accounts: able, onDone: _back)
            : StartPage(key: key, prefs: _p, onPaired: _paired, adding: _accounts.all.isNotEmpty, onBack: _back, server: s?.shop == null ? s?.server : null, message: s == null
                ? tr('That QR code is from a LARIS without a secure (https) address, so this app cannot use it.', 'Kod QR itu daripada LARIS tanpa alamat selamat (https), jadi aplikasi ini tidak dapat menggunakannya.', '该二维码来自没有安全（https）地址的 LARIS，此应用无法使用。', 'அந்த QR குறியீடு பாதுகாப்பான (https) முகவரி இல்லாத LARIS இலிருந்து வந்தது, எனவே இந்தச் செயலியால் அதைப் பயன்படுத்த முடியாது.')
                : asks ? tr('Sign in on this phone first. Then scan the code again.', 'Log masuk pada telefon ini dahulu. Kemudian imbas kod itu semula.', '请先在这部手机上登录，然后再扫一次。', 'முதலில் இந்தத் தொலைபேசியில் உள்நுழையவும். பிறகு குறியீட்டை மீண்டும் ஸ்கேன் செய்யவும்.') : ''));
  }

  void _back() => setState(() => _over = null);

  /// A computer is signed in at the server that showed the code; a shop can be linked to any account. The one in use comes first.
  List<Account> _able(Scan s) {
    final l = [for (final a in _accounts.all) if (a.signsIn && (s.shop != null || a.server == s.server)) a];
    final now = _accounts.current;
    return l.contains(now) ? [now!, ...l.where((a) => a != now)] : l;
  }

  /// The website's Connect page came back with a one-time code: only good for this phone's key, and only when this app asked.
  Future<void> _link() async {
    String? code;
    try { code = await PhoneKeys.takeLink(); } on MissingPluginException catch (_) {}
    final server = _p.getString('pending');
    if (code == null || server == null || _joining || !mounted) return;
    setState(() { _joining = true; _message = ''; });
    final (title, sub) = (tr('Connect this phone', 'Sambungkan telefon ini', '连接此手机', 'இந்தத் தொலைபேசியை இணை'), tr('Confirm it is you', 'Sahkan ini anda', '请确认是您本人', 'இது நீங்கள்தான் என்பதை உறுதிசெய்யவும்'));
    try {
      // The same person again: the server has replaced this phone's earlier entry, and the first look finds that one gone.
      final p = await Api(server).pair(code, phoneName.isEmpty ? 'Phone' : phoneName, title: title, subtitle: sub);
      await _p.remove('pending');
      await _paired(Account(server, p.device, signsIn: true, name: p.name, org: p.org));
    } on PlatformException catch (e) {
      _message = e.code == 'cancelled' ? tr('That was cancelled. Sign in again.', 'Dibatalkan. Log masuk semula.', '已取消，请重新登录。', 'அது ரத்து செய்யப்பட்டது. மீண்டும் உள்நுழையவும்.') : needsLock();
    } on ApiError catch (e) {
      _message = e.message;
    } finally {
      if (mounted) setState(() => _joining = false);
    }
  }

  Future<void> _paired(Account a) async {
    await _accounts.add(a);
    if (!mounted) return;
    Navigator.of(context).popUntil((r) => r.isFirst);
    setState(() { _message = ''; _over = null; });
  }

  Future<void> _unpair(Account a) async {
    await _accounts.remove(a);
    if (_accounts.all.isEmpty) {
      accountLanguage = '';
      for (final k in ['device', 'pending', 'language']) { await _p.remove(k); }
    }
    for (final k in ['server', 'signs_in']) { await _p.remove(k); } // of build 8 and before
    if (mounted) setState(() {});
  }

  Future<void> _use(Account a) async {
    await _accounts.use(a);
    if (mounted) setState(() => _message = '');
  }

  void _add() => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => StartPage(prefs: _p, onPaired: _paired, adding: true)));

  @override
  Widget build(BuildContext context) {
    if (_joining) return Scaffold(body: Center(child: Column(mainAxisSize: MainAxisSize.min, children: [const CircularProgressIndicator(), const SizedBox(height: 16), Text(tr('Connecting this phone...', 'Menyambungkan telefon ini...', '正在连接此手机...', 'இந்தத் தொலைபேசியை இணைக்கிறது...'))])));
    if (_looking) return const Scaffold();
    if (_over case final o?) return PopScope(canPop: false, onPopInvokedWithResult: (done, _) { if (!done) _back(); }, child: o);
    final a = _accounts.current;
    if (a == null) return StartPage(prefs: _p, onPaired: _paired, message: _message);
    // a new page for each account: the one before is locked and forgotten
    return WaitingPage(key: ValueKey(a.device), account: a, all: _accounts.all, message: _message, onConnect: () => startConnect(_p, a.server), onUnpair: _unpair, onUse: _use, onAdd: _add, onKnown: _accounts.save);
  }
}

// ------------------------------------------------------------------ pairing

class PairPage extends StatefulWidget {
  const PairPage({super.key, required this.onPaired, this.server = defaultServer, this.code = '', this.onBack});
  final VoidCallback? onBack; // set when nothing is underneath to go back to
  final String server, code;
  final Future<void> Function(Account) onPaired;
  @override
  State<PairPage> createState() => _PairPageState();
}

class _PairPageState extends State<PairPage> {
  late final _server = TextEditingController(text: widget.server);
  late final _code = TextEditingController(text: widget.code);
  final _name = TextEditingController(text: phoneName.isEmpty ? tr('My phone', 'Telefon saya', '我的手机', 'என் தொலைபேசி') : phoneName);
  String _error = '';
  bool _busy = false;

  Future<void> _pair() async {
    final server = cleanServer(_server.text);
    final code = _code.text.replaceAll(RegExp(r'\s'), '');
    if (server == null) return setState(() => _error = tr('Type the server address, starting with https://', 'Taip alamat pelayan, bermula dengan https://', '请输入以 https:// 开头的服务器地址', 'https:// இல் தொடங்கும் சேவையக முகவரியைத் தட்டச்சு செய்யவும்'));
    if (!RegExp(r'^\d{9}$').hasMatch(code)) return setState(() => _error = tr('The code has 9 digits.', 'Kod itu 9 digit.', '代码为 9 位数字。', 'குறியீட்டில் 9 இலக்கங்கள் உள்ளன.'));
    setState(() { _busy = true; _error = ''; });
    try {
      final p = await Api(server).pair(code, _name.text.trim().isEmpty ? 'Phone' : _name.text.trim(),
          title: tr('Pair this phone', 'Pasangkan telefon ini', '配对此手机', 'இந்தத் தொலைபேசியை இணை'), subtitle: tr('Confirm it is you', 'Sahkan ini anda', '请确认是您本人', 'இது நீங்கள்தான் என்பதை உறுதிசெய்யவும்'));
      await widget.onPaired(Account(server, p.device, name: p.name, org: p.org)); // closes this page
    } on PlatformException catch (e) {
      setState(() => _error = e.code == 'cancelled' ? tr('Pairing was cancelled.', 'Pemasangan dibatalkan.', '配对已取消。', 'இணைத்தல் ரத்து செய்யப்பட்டது.') : needsLock());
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
      appBar: AppBar(leading: widget.onBack == null ? null : BackButton(onPressed: widget.onBack), title: Text(tr('Pairing code', 'Kod pemasangan', '配对码', 'இணைக்கும் குறியீடு'))),
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.all(20), children: [
          Text(tr('Pair this phone', 'Pasangkan telefon ini', '配对此手机', 'இந்தத் தொலைபேசியை இணை'), style: t.textTheme.headlineSmall),
          const SizedBox(height: 8),
          Text(tr('A paired phone approves sign-ins. To also sign in here, go back and use Sign in. On the LARIS website open Account, Two-step sign-in, Approve sign-ins on your phone, and choose Pair a phone. Type the code it shows here.',
              'Telefon berpasangan meluluskan log masuk. Untuk log masuk di sini juga, kembali dan guna Log masuk. Di laman web LARIS buka Akaun, Log masuk dua langkah, Luluskan log masuk pada telefon anda, dan pilih Pasangkan telefon. Taip kod yang dipaparkan di sini.', '已配对的手机可批准登录。若也要在这里登录，请返回并使用“登录”。在 LARIS 网站打开“账户”、“两步验证”、“在手机上批准登录”，选择“配对手机”，然后在这里输入显示的代码。', 'இணைக்கப்பட்ட தொலைபேசி உள்நுழைவுகளை அனுமதிக்கும். இங்கேயும் உள்நுழைய, பின்சென்று “உள்நுழை” என்பதைப் பயன்படுத்தவும். LARIS இணையதளத்தில் கணக்கு, இருபடி உள்நுழைவு, உள்நுழைவுகளை தொலைபேசியில் அனுமதிக்கவும் என்பதைத் திறந்து, தொலைபேசியை இணை என்பதைத் தேர்ந்தெடுக்கவும். அங்கே காட்டும் குறியீட்டை இங்கே தட்டச்சு செய்யவும்.')),
          const SizedBox(height: 20),
          TextField(controller: _server, keyboardType: TextInputType.url, autocorrect: false, decoration: InputDecoration(labelText: tr('Server', 'Pelayan', '服务器', 'சேவையகம்'), border: const OutlineInputBorder())),
          const SizedBox(height: 14),
          TextField(
            controller: _code,
            keyboardType: TextInputType.number,
            inputFormatters: [FilteringTextInputFormatter.allow(RegExp(r'[0-9 ]')), LengthLimitingTextInputFormatter(11)],
            style: const TextStyle(fontSize: 24, letterSpacing: 4),
            decoration: InputDecoration(labelText: tr('Pairing code (9 digits)', 'Kod pemasangan (9 digit)', '配对码（9 位数字）', 'இணைக்கும் குறியீடு (9 இலக்கங்கள்)'), border: const OutlineInputBorder()),
          ),
          const SizedBox(height: 14),
          TextField(controller: _name, inputFormatters: [LengthLimitingTextInputFormatter(60)], decoration: InputDecoration(labelText: tr('Name for this phone', 'Nama untuk telefon ini', '此手机的名称', 'இந்தத் தொலைபேசிக்கான பெயர்'), border: const OutlineInputBorder())),
          if (_error.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 14), child: Text(_error, style: TextStyle(color: t.colorScheme.error), semanticsLabel: _error)),
          const SizedBox(height: 20),
          FilledButton(onPressed: _busy ? null : _pair, child: Padding(padding: const EdgeInsets.all(8), child: Text(_busy ? tr('Pairing...', 'Memasangkan...', '正在配对...', 'இணைக்கிறது...') : tr('Pair this phone', 'Pasangkan telefon ini', '配对此手机', 'இந்தத் தொலைபேசியை இணை')))),
          const SizedBox(height: 20),
          SelectableText(tr('Help: open $defaultServer/#/support/android in a browser. Something wrong: $defaultServer/#/report?app=android', 'Bantuan: buka $defaultServer/#/support/android dalam pelayar. Ada masalah: $defaultServer/#/report?app=android', '帮助：在浏览器打开 $defaultServer/#/support/android。遇到问题：$defaultServer/#/report?app=android', 'உதவி: உலாவியில் $defaultServer/#/support/android ஐத் திறக்கவும். ஏதேனும் தவறா: $defaultServer/#/report?app=android'), style: t.textTheme.bodySmall),
        ]),
      ),
    );
  }
}

// ------------------------------------------------------------------ waiting sign-ins

class WaitingPage extends StatefulWidget {
  const WaitingPage({super.key, required this.account, required this.all, required this.onUnpair, required this.onConnect, required this.onUse, required this.onAdd, required this.onKnown, this.message = ''});
  final Account account;
  final List<Account> all; // sign-ins are shown for every one of them
  final String message;
  final Future<String?> Function() onConnect;
  final Future<void> Function(Account) onUnpair, onUse;
  final Future<void> Function() onKnown;
  final VoidCallback onAdd;
  @override
  State<WaitingPage> createState() => _WaitingPageState();
}

class _WaitingPageState extends State<WaitingPage> with WidgetsBindingObserver {
  final _waiting = <Account, List<Challenge>>{};
  List<(Account, Challenge)> get _list => [for (final a in widget.all) for (final c in _waiting[a] ?? const <Challenge>[]) (a, c)];
  final _unseen = <Account>{}; // other accounts whose server gave no answer
  String _problem = '';
  bool _down = false; // the server is not answering (no network, proxy 502/504, or LARIS's own 503)
  bool _loaded = false, _busy = false;
  final _looking = <Account>{};
  late final Desk? _desk = widget.account.signsIn ? Desk(widget.account.api) : null;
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
    if (!_desk.open) return;
    _push();
    final (a, name, org) = (widget.account, '${_desk.me!['name'] ?? ''}', '${(_desk.me!['org'] as Map?)?['name'] ?? ''}');
    if (a.name == name && a.org == org) return;
    a.name = name; a.org = org;
    unawaited(widget.onKnown());
  }

  /// Every account's server gets the same address. One that cannot be reached keeps what it had.
  Future<void> _register(String token) => Future.wait([for (final a in widget.all) a.api.registerPush(token).catchError((_) {})]);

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
      if (token != null) await _register(token);
      // ignore: deprecated_member_use
      _onToken = m.onTokenRefresh.listen(_register);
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

  /// Each account by itself, so a server that is off does not hold up the others.
  Future<void> _look() async { if (!_busy) await Future.wait([for (final a in widget.all) _lookAt(a)]); }

  Future<void> _lookAt(Account a) async {
    if (!_looking.add(a)) return;
    final here = a == widget.account;
    try {
      final l = await a.api.waiting();
      if (mounted) setState(() { if (l.isNotEmpty && _list.isEmpty) _tab = 'home'; _waiting[a] = l; _unseen.remove(a); if (here) { _problem = ''; _down = false; _loaded = true; } });
    } on ApiError catch (e) {
      if (!mounted) return;
      if (e.code == 'bad_device') {
        // the phone was removed on the website
        if (here) _timer?.cancel();
        _waiting.remove(a); _unseen.remove(a);
        await widget.onUnpair(a);
      } else if (!here) {
        setState(() => _unseen.add(a));
      } else {
        setState(() {
          _down = e.serviceDown || e.serviceUnavailable;
          _problem = e.serviceDown ? tr('Cannot reach the server. Check your connection.', 'Tidak dapat sambung ke pelayan. Semak sambungan anda.', '无法连接服务器，请检查网络。', 'சேவையகத்தை அடைய முடியவில்லை. உங்கள் இணைப்பைச் சரிபார்க்கவும்.') : e.message;
          _loaded = true;
        });
      }
    } on PlatformException {
      if (mounted && !here) setState(() => _unseen.add(a));
      if (mounted && here) {
        setState(() {
          _problem = tr('This phone\'s keys are not available. Unpair and pair again.', 'Kunci telefon ini tidak tersedia. Nyahpasang dan pasangkan semula.', '此手机的密钥不可用。请解除配对后重新配对。', 'இந்தத் தொலைபேசியின் விசைகள் கிடைக்கவில்லை. இணைப்பை நீக்கி மீண்டும் இணைக்கவும்.');
          _loaded = true;
        });
      }
    } finally {
      _looking.remove(a);
    }
  }

  Future<void> _answer(Account a, Challenge c, int choice, bool approve) async {
    if (approve && !await sureOnThisPhone(context) || !mounted) return;
    setState(() => _busy = true);
    final m = ScaffoldMessenger.of(context);
    try {
      final ok = await a.api.answer(c.id, choice, approve,
          title: c.change ? (approve ? tr('Approve this change', 'Luluskan perubahan ini', '批准此更改', 'இந்த மாற்றத்தை அனுமதி') : tr('Refuse this change', 'Tolak perubahan ini', '拒绝此更改', 'இந்த மாற்றத்தை மறு')) : approve ? tr('Approve this sign-in', 'Luluskan log masuk ini', '批准此登录', 'இந்த உள்நுழைவை அனுமதி') : tr('Refuse this sign-in', 'Tolak log masuk ini', '拒绝此登录', 'இந்த உள்நுழைவை மறு'), subtitle: tr('Confirm it is you', 'Sahkan ini anda', '请确认是您本人', 'இது நீங்கள்தான் என்பதை உறுதிசெய்யவும்'));
      m.showSnackBar(SnackBar(content: Text(ok ? tr('Approved. You can go back to the computer.', 'Diluluskan. Anda boleh kembali ke komputer.', '已批准，您可以回到电脑前了。', 'அனுமதிக்கப்பட்டது. நீங்கள் கணினிக்குத் திரும்பலாம்.') : tr('Refused.', 'Ditolak.', '已拒绝。', 'மறுக்கப்பட்டது.'))));
    } on PlatformException catch (e) {
      if (e.code != 'cancelled') m.showSnackBar(SnackBar(content: Text(tr('Could not confirm. Try again.', 'Tidak dapat mengesahkan. Cuba lagi.', '无法确认，请再试一次。', 'உறுதிசெய்ய முடியவில்லை. மீண்டும் முயலவும்.'))));
    } on ApiError catch (e) {
      m.showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _busy = false);
      unawaited(_look());
    }
  }

  Future<void> _scan() async {
    final m = ScaffoldMessenger.of(context), e = await scanCode();
    if (e != null) m.showSnackBar(SnackBar(content: Text(e)));
  }

  Future<void> _confirmUnpair() async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (c) => AlertDialog(
        title: Text(tr('Take this phone off your account?', 'Keluarkan telefon ini daripada akaun anda?', '要将此手机从您的账户移除吗？', 'இந்தத் தொலைபேசியை உங்கள் கணக்கிலிருந்து நீக்கவா?')),
        content: Text((widget.all.length > 1 ? '${widget.account.title}\n${widget.account.subtitle}\n\n' : '') + tr('It is signed out and can no longer approve sign-ins. You can connect it again any time.', 'Ia dilog keluar dan tidak lagi boleh meluluskan log masuk. Anda boleh menyambungnya semula bila-bila masa.', '手机将登出，且不能再批准登录。您可以随时重新连接。', 'அது வெளியேற்றப்படும், இனி உள்நுழைவுகளை அனுமதிக்க முடியாது. எப்போது வேண்டுமானாலும் மீண்டும் இணைக்கலாம்.')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c, false), child: Text(tr('Cancel', 'Batal', '取消', 'ரத்து செய்'))),
          TextButton(onPressed: () => Navigator.pop(c, true), child: Text(tr('Remove', 'Keluarkan', '移除', 'நீக்கு'))),
        ],
      ),
    );
    if (yes != true || !mounted) return;
    final m = ScaffoldMessenger.of(context);
    try {
      await widget.account.api.leave(title: tr('Remove this phone', 'Keluarkan telefon ini', '移除此手机', 'இந்தத் தொலைபேசியை நீக்கு'), subtitle: tr('Confirm it is you', 'Sahkan ini anda', '请确认是您本人', 'இது நீங்கள்தான் என்பதை உறுதிசெய்யவும்'));
      await widget.onUnpair(widget.account);
    } on PlatformException catch (e) {
      if (e.code != 'cancelled') await widget.onUnpair(widget.account); // its keys are gone: nothing left here to sign with
    } on ApiError catch (e) {
      if (e.code == 'bad_device') return widget.onUnpair(widget.account);
      m.showSnackBar(SnackBar(content: Text(e.status == 404 && e.code != 'last_phone' ? tr('This server is older. Remove the phone on the website, under Account.', 'Pelayan ini lebih lama. Keluarkan telefon di laman web, di bawah Akaun.', '此服务器版本较旧。请在网站的“账户”中移除手机。', 'இந்தச் சேவையகம் பழையது. இணையதளத்தில், கணக்கு என்பதன் கீழ் தொலைபேசியை நீக்கவும்.') : e.message)));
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
    final gone = tr('Cannot reach the server. Check your connection.', 'Tidak dapat sambung ke pelayan. Semak sambungan anda.', '无法连接服务器，请检查网络。', 'சேவையகத்தை அடைய முடியவில்லை. உங்கள் இணைப்பைச் சரிபார்க்கவும்.');
    final d = _desk;
    final tabs = [
      (id: 'home', icon: Icons.home_outlined, name: tr('Home', 'Utama', '首页', 'முகப்பு')),
      if (d != null && d.open) ...[
        if (d.hasCustomers) (id: 'customers', icon: Icons.forum_outlined, name: tr('Customers', 'Pelanggan', '客户', 'விசாரணை')),
        if (d.hasJobs) (id: 'jobs', icon: Icons.work_outline, name: tr('Jobs', 'Kerja', '工单', 'வேலைகள்')),
        if (d.hasDeliveries) (id: 'deliveries', icon: Icons.local_shipping_outlined, name: tr('Deliveries', 'Hantar', '送货', 'விநியோகம்')),
      ],
    ];
    final tab = tabs.any((x) => x.id == _tab) ? _tab : 'home';
    return Scaffold(
      appBar: AppBar(
        leading: Padding(padding: const EdgeInsets.all(12), child: Image.asset('assets/laris-mark.png', excludeFromSemantics: true)),
        title: Text('${(_desk?.me?['org'] as Map?)?['name'] ?? 'LARIS'}', overflow: TextOverflow.ellipsis),
        actions: [
          if (tab != 'home') IconButton(icon: const Icon(Icons.qr_code_scanner), tooltip: tr('Scan QR code', 'Imbas kod QR', '扫描二维码', 'QR ஐ ஸ்கேன் செய்'), onPressed: _scan),
          PopupMenuButton<Object>(
          icon: const Icon(Icons.account_circle_outlined),
          tooltip: tr('Accounts', 'Akaun', '账户', 'கணக்குகள்'),
          onSelected: (x) => switch (x) { Account a when a != widget.account => widget.onUse(a), 'add' => widget.onAdd(), 'unpair' => _confirmUnpair(), _ => null },
          itemBuilder: (_) => [
            for (final a in widget.all) CheckedPopupMenuItem<Object>(value: a, checked: a == widget.account,
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
                Text(a.title, maxLines: 1, overflow: TextOverflow.ellipsis),
                if (a.subtitle.isNotEmpty) Text(a.subtitle, maxLines: 2, overflow: TextOverflow.ellipsis, style: t.textTheme.bodySmall),
              ])),
            const PopupMenuDivider(),
            PopupMenuItem<Object>(value: 'add', child: Text(tr('Add another account', 'Tambah akaun lain', '添加其他账户', 'மற்றொரு கணக்கைச் சேர்'))),
            PopupMenuItem<Object>(value: 'unpair', child: Text(widget.all.length > 1 ? tr('Remove this account', 'Keluarkan akaun ini', '移除此账户', 'இந்தக் கணக்கை நீக்கு') : tr('Remove this phone', 'Keluarkan telefon ini', '移除此手机', 'இந்தத் தொலைபேசியை நீக்கு'))),
          ],
        )],
      ),
      // Home is what the app opens on: one big button with words. The other tabs have the same as an icon at the top, so their lists stay free.
      floatingActionButtonLocation: FloatingActionButtonLocation.centerFloat,
      floatingActionButton: tab != 'home' ? null : FloatingActionButton.extended(
        onPressed: _scan,
        backgroundColor: t.colorScheme.primary,
        foregroundColor: t.colorScheme.onPrimary,
        icon: const Icon(Icons.qr_code_scanner, size: 28),
        label: Text(tr('Scan QR code', 'Imbas kod QR', '扫描二维码', 'QR ஐ ஸ்கேன் செய்'), style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600)),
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
            : ListView(padding: const EdgeInsets.fromLTRB(16, 16, 16, 96), children: [ // room under the last card for the scan button
                if (widget.message.isNotEmpty || _problem.isNotEmpty) Padding(padding: const EdgeInsets.only(bottom: 14), child: Semantics(liveRegion: true, child: Text(_problem.isNotEmpty ? _problem : widget.message, style: TextStyle(color: t.colorScheme.error)))),
                for (final (a, c) in _list) SignInCard(key: ValueKey(c.id), c: c, busy: _busy, who: widget.all.length > 1 ? [a.title, if (a.name.isNotEmpty) a.name].join(', ') : '', onAnswer: (n, yes) => _answer(a, c, n, yes)),
                if (_unseen.isNotEmpty) Padding(padding: const EdgeInsets.only(bottom: 14), child: Semantics(liveRegion: true, child: Text(
                    tr('Sign-ins for ${_unseen.map((a) => a.title).join(', ')} cannot be seen right now: no answer from there.', 'Log masuk untuk ${_unseen.map((a) => a.title).join(', ')} tidak dapat dilihat sekarang: tiada jawapan dari sana.', '目前看不到 ${_unseen.map((a) => a.title).join(', ')} 的登录请求：对方没有回应。', '${_unseen.map((a) => a.title).join(', ')} க்கான உள்நுழைவுகளை இப்போது பார்க்க முடியவில்லை: அங்கிருந்து பதில் இல்லை.'), style: TextStyle(color: t.colorScheme.error)))),
                if (_desk != null) _desk.open ? Board(desk: _desk, onTab: (t) => setState(() => _tab = t)) : UnlockCard(desk: _desk)
                else Card(child: Padding(padding: const EdgeInsets.all(18), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Text(tr('See your business here too', 'Lihat perniagaan anda di sini juga', '在这里也能查看您的生意', 'உங்கள் வணிகத்தை இங்கேயும் பாருங்கள்'), style: t.textTheme.titleMedium),
                  const SizedBox(height: 4),
                  Text(tr('This phone only approves sign-ins now. Sign in to see your customers, jobs and deliveries.', 'Telefon ini hanya meluluskan log masuk sekarang. Log masuk untuk melihat pelanggan, kerja dan penghantaran anda.', '此手机目前只能批准登录。登录后可查看客户、工单和送货。', 'இந்தத் தொலைபேசி இப்போது உள்நுழைவுகளை மட்டும் அனுமதிக்கிறது. உங்கள் வாடிக்கையாளர்கள், வேலைகள், விநியோகங்களைப் பார்க்க உள்நுழையவும்.')),
                  const SizedBox(height: 12),
                  FilledButton(onPressed: _connect, child: Text(tr('Sign in', 'Log masuk', '登录', 'உள்நுழை'))),
                ]))),
                if (_list.isEmpty) ListTile(
                  leading: _loaded ? Icon(Icons.verified_user_outlined, color: t.colorScheme.primary) : const SizedBox(width: 24, height: 24, child: CircularProgressIndicator(strokeWidth: 2)),
                  title: Text(_loaded ? tr('No sign-in is waiting', 'Tiada log masuk menunggu', '没有待批准的登录', 'காத்திருக்கும் உள்நுழைவு இல்லை') : tr('Looking for sign-ins', 'Mencari log masuk', '正在查找登录请求', 'உள்நுழைவுகளைத் தேடுகிறது')),
                  subtitle: Text(tr('When you sign in to LARIS on a computer, the request appears here. Keep this app open.', 'Apabila anda log masuk ke LARIS pada komputer, permintaan akan muncul di sini. Biarkan aplikasi ini terbuka.', '当您在电脑上登录 LARIS 时，请求会显示在这里。请保持此应用打开。', 'நீங்கள் கணினியில் LARIS இல் உள்நுழையும்போது கோரிக்கை இங்கே தோன்றும். இந்தச் செயலியைத் திறந்தே வைத்திருக்கவும்.')),
                ),
              ]),
      ),
    );
  }
}

/// One waiting sign-in. The person types the number from the computer: with buttons to choose from, one tap in three is a lucky guess.
class SignInCard extends StatefulWidget {
  const SignInCard({super.key, required this.c, required this.busy, required this.onAnswer, this.who = ''});
  final Challenge c;
  final String who; // which account, when there are several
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
          Text(c.change ? tr('A change to your account is waiting', 'Perubahan pada akaun anda sedang menunggu', '有一项账户更改待确认', 'உங்கள் கணக்கில் ஒரு மாற்றம் காத்திருக்கிறது') : tr('Someone is signing in', 'Seseorang sedang log masuk', '有人正在登录', 'யாரோ உள்நுழைகிறார்கள்'), style: t.textTheme.titleLarge),
          if (widget.who.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 4), child: Text(widget.who, style: t.textTheme.titleMedium)),
          const SizedBox(height: 4),
          Text(tr('From ${c.ip}', 'Dari ${c.ip}', '来自 ${c.ip}', '${c.ip} இலிருந்து')),
          if (c.agent.isNotEmpty) Text(browser(c.agent), maxLines: 2, overflow: TextOverflow.ellipsis, style: t.textTheme.bodySmall),
          const SizedBox(height: 14),
          TextField(
            controller: _number,
            keyboardType: TextInputType.number,
            inputFormatters: [FilteringTextInputFormatter.digitsOnly, LengthLimitingTextInputFormatter(2)],
            textAlign: TextAlign.center,
            style: const TextStyle(fontSize: 32, fontWeight: FontWeight.w600, letterSpacing: 6),
            decoration: InputDecoration(labelText: tr('The number on the sign-in screen', 'Nombor pada skrin log masuk', '登录画面上的数字', 'உள்நுழைவுத் திரையில் உள்ள எண்'), border: const OutlineInputBorder()),
            onChanged: (_) => setState(() {}),
            onSubmitted: (_) { if (ready) widget.onAnswer(n, true); },
          ),
          const SizedBox(height: 12),
          FilledButton(onPressed: ready ? () => widget.onAnswer(n, true) : null, child: Padding(padding: const EdgeInsets.all(8), child: Text(tr('Approve', 'Luluskan', '批准', 'அனுமதி')))),
          const SizedBox(height: 6),
          TextButton(onPressed: widget.busy ? null : () => widget.onAnswer(0, false), child: Text(tr('No, it was not me', 'Tidak, bukan saya', '不，不是我', 'இல்லை, அது நான் அல்ல'))),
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
            child: Text(unavailable ? tr('LARIS cannot do this right now', 'LARIS tidak dapat melakukannya sekarang', 'LARIS 目前无法执行此操作', 'LARIS ஆல் இப்போது இதைச் செய்ய முடியவில்லை') : tr('Cannot reach LARIS', 'Tidak dapat sambung ke LARIS', '无法连接 LARIS', 'LARIS ஐ அடைய முடியவில்லை'), style: t.textTheme.titleLarge, textAlign: TextAlign.center),
          ),
          const SizedBox(height: 8),
          Text(
            unavailable
                ? tr('The server says a part it needs, such as the database, is not available. Nothing is lost.', 'Pelayan memaklumkan satu bahagian yang diperlukan, seperti pangkalan data, tidak tersedia. Tiada apa yang hilang.', '服务器表示所需的某个部分（例如数据库）不可用。没有任何资料丢失。', 'தரவுத்தளம் போன்ற தேவையான ஒரு பகுதி கிடைக்கவில்லை எனச் சேவையகம் சொல்கிறது. எதுவும் இழக்கப்படவில்லை.')
                : tr('This phone got no answer. Check your internet connection. If other apps work, the LARIS server may be restarting: that usually takes a minute or two.',
                    'Telefon ini tidak mendapat jawapan. Semak sambungan internet anda. Jika aplikasi lain berfungsi, pelayan LARIS mungkin sedang dimulakan semula: ini biasanya mengambil seminit dua.', '手机没有收到回应。请检查网络。如果其他应用正常，可能是 LARIS 服务器正在重启，通常需要一两分钟。', 'இந்தத் தொலைபேசிக்குப் பதில் வரவில்லை. உங்கள் இணைய இணைப்பைச் சரிபார்க்கவும். மற்ற செயலிகள் வேலை செய்தால், LARIS சேவையகம் மறுதொடக்கம் ஆகிக்கொண்டிருக்கலாம்: வழக்கமாக ஓரிரு நிமிடங்கள் ஆகும்.'),
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 6),
          Text(tr('This app looks again every few seconds by itself.', 'Aplikasi ini mencuba semula sendiri setiap beberapa saat.', '此应用每隔几秒会自动重试。', 'இந்தச் செயலி சில விநாடிகளுக்கு ஒருமுறை தானாகவே மீண்டும் பார்க்கும்.'), style: t.textTheme.bodySmall, textAlign: TextAlign.center),
          const SizedBox(height: 18),
          FilledButton(onPressed: onRetry, child: Text(tr('Try again now', 'Cuba lagi sekarang', '立即重试', 'இப்போதே மீண்டும் முயல்க'))),
        ]),
      ),
    );
  }
}

import 'dart:async';

import 'dart:io' show Platform;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'accounts.dart';
import 'api.dart';
import 'keys.dart';
import 'main.dart';
import 'scan.dart';

/// Opens Connect this phone on the website with this phone's key fingerprint. The website answers through the app's own address (Root._link).
/// Returns what to tell the person when it could not start.
Future<String?> startConnect(SharedPreferences prefs, String server) async {
  try {
    if (!await Api(server).canConnect()) {
      return tr('That address has no LARIS that can sign in this app yet. Update that server, or use a 9-digit pairing code from it.',
          'Alamat itu tiada LARIS yang boleh log masuk aplikasi ini lagi. Kemas kini pelayan itu, atau guna kod pemasangan 9 digit daripadanya.', '该地址的 LARIS 还不能让此应用登录。请更新该服务器，或使用它的 9 位配对码。', 'அந்த முகவரியில் இந்தச் செயலியை உள்நுழையச் செய்யக்கூடிய LARIS இன்னும் இல்லை. அந்தச் சேவையகத்தைப் புதுப்பிக்கவும், அல்லது அதன் 9 இலக்க இணைக்கும் குறியீட்டைப் பயன்படுத்தவும்.');
    }
    final keys = await PhoneKeys.publicKeys(server);
    await prefs.setString('pending', server);
    await PhoneKeys.open('$server/#/connect?key=${keys.thumb}');
    return null;
  } on PlatformException {
    return needsLock();
  } on ApiError catch (e) {
    return e.serviceDown ? tr('Cannot reach that server. Check the address and your connection.', 'Tidak dapat sambung ke pelayan itu. Semak alamat dan sambungan anda.', '无法连接该服务器。请检查地址和网络。', 'அந்தச் சேவையகத்தை அடைய முடியவில்லை. முகவரியையும் உங்கள் இணைப்பையும் சரிபார்க்கவும்.') : e.message;
  }
}

String needsLock() => Platform.isIOS
    ? tr('This iPhone needs a passcode before it can be used with LARIS.', 'iPhone ini perlu kod laluan sebelum boleh digunakan dengan LARIS.', '这部 iPhone 需要先设置密码才能使用 LARIS。', 'LARIS உடன் பயன்படுத்தும் முன், இந்த iPhone க்கு கடவுக்குறியீடு தேவை.')
    : tr('This phone needs a screen lock (PIN, pattern or fingerprint) before it can be used with LARIS.', 'Telefon ini perlu kunci skrin (PIN, corak atau cap jari) sebelum boleh digunakan dengan LARIS.', '手机需要先设置屏幕锁（PIN、图案或指纹）才能使用 LARIS。', 'LARIS உடன் பயன்படுத்தும் முன், இந்தத் தொலைபேசிக்குத் திரைப் பூட்டு (PIN, வடிவம் அல்லது கைரேகை) தேவை.');

/// The first screen: which LARIS, then sign in on its website.
class StartPage extends StatefulWidget {
  const StartPage({super.key, required this.prefs, required this.onPaired, this.message = '', this.adding = false, this.server, this.onBack});
  final VoidCallback? onBack; // set when nothing is underneath to go back to
  final String? server; // from a QR code
  final SharedPreferences prefs;
  final Future<void> Function(Account) onPaired;
  final bool adding;
  final String message;
  @override
  State<StartPage> createState() => _StartPageState();
}

class _StartPageState extends State<StartPage> {
  late final _server = TextEditingController(text: widget.server);
  late bool _own = widget.server != null && widget.server != defaultServer;
  bool _busy = false;
  String _error = '';

  @override
  void dispose() {
    _server.dispose();
    super.dispose();
  }

  Future<void> _go() async {
    final server = cleanServer(_own ? _server.text : defaultServer);
    if (server == null) return setState(() => _error = tr('Type the server address, starting with https://', 'Taip alamat pelayan, bermula dengan https://', '请输入以 https:// 开头的服务器地址', 'https:// இல் தொடங்கும் சேவையக முகவரியைத் தட்டச்சு செய்யவும்'));
    setState(() { _busy = true; _error = ''; });
    final e = await startConnect(widget.prefs, server);
    if (mounted) setState(() { _busy = false; _error = e ?? ''; });
  }

  Future<void> _scan() async {
    setState(() { _busy = true; _error = ''; });
    final e = await scanCode();
    if (mounted) setState(() { _busy = false; _error = e ?? ''; });
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final error = _error.isNotEmpty ? _error : widget.message;
    return Scaffold(
      appBar: widget.adding ? AppBar(leading: widget.onBack == null ? null : BackButton(onPressed: widget.onBack), title: Text(tr('Add another account', 'Tambah akaun lain', '添加其他账户', 'மற்றொரு கணக்கைச் சேர்'))) : null,
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.fromLTRB(20, 36, 20, 20), children: [
          Align(alignment: Alignment.centerLeft, child: Image.asset('assets/laris-mark.png', height: 56, semanticLabel: 'LARIS')),
          const SizedBox(height: 20),
          Text(tr('Sign in to LARIS', 'Log masuk ke LARIS', '登录 LARIS', 'LARIS இல் உள்நுழை'), style: t.textTheme.headlineMedium),
          const SizedBox(height: 8),
          Text(tr('Your browser opens. Sign in there the way you always do, then press Connect this phone.', 'Pelayar anda dibuka. Log masuk di sana seperti biasa, kemudian tekan Sambungkan telefon ini.', '浏览器将打开。请照常登录，然后按“连接此手机”。', 'உங்கள் உலாவி திறக்கும். வழக்கம்போல் அங்கே உள்நுழைந்து, இந்தத் தொலைபேசியை இணை என்பதை அழுத்தவும்.')),
          if (widget.adding) Padding(padding: const EdgeInsets.only(top: 8), child: Text(tr('If the browser is still signed in as someone else, press Use another account there.', 'Jika pelayar masih dilog masuk sebagai orang lain, tekan Guna akaun lain di sana.', '如果浏览器仍登录着其他人的账户，请在那里按“使用其他账户”。', 'உலாவியில் வேறொருவர் உள்நுழைந்திருந்தால், அங்கே வேறு கணக்கைப் பயன்படுத்து என்பதை அழுத்தவும்.'))),
          const SizedBox(height: 20),
          SegmentedButton<bool>(
            segments: [
              ButtonSegment(value: false, label: const Text('LARIS Cloud')),
              ButtonSegment(value: true, label: Text(tr('Our own server', 'Pelayan sendiri', '我们自己的服务器', 'எங்கள் சொந்தச் சேவையகம்'))),
            ],
            selected: {_own},
            showSelectedIcon: false,
            onSelectionChanged: (s) => setState(() { _own = s.first; _error = ''; }),
          ),
          const SizedBox(height: 14),
          if (_own)
            TextField(controller: _server, keyboardType: TextInputType.url, autocorrect: false, onSubmitted: (_) => _go(),
                decoration: InputDecoration(labelText: tr('Address of your LARIS server', 'Alamat pelayan LARIS anda', '您的 LARIS 服务器地址', 'உங்கள் LARIS சேவையகத்தின் முகவரி'), hintText: 'https://laris.example.my', border: const OutlineInputBorder()))
          else
            Text(Uri.parse(defaultServer).host, style: t.textTheme.bodySmall),
          if (error.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 14), child: Semantics(liveRegion: true, child: Text(error, style: TextStyle(color: t.colorScheme.error))))
          else if (widget.server != null) Padding(padding: const EdgeInsets.only(top: 14), child: Semantics(liveRegion: true, child: Text(tr('Code scanned. Now press Sign in.', 'Kod telah diimbas. Sekarang tekan Log masuk.', '已扫描。现在请按“登录”。', 'குறியீடு ஸ்கேன் செய்யப்பட்டது. இப்போது உள்நுழை என்பதை அழுத்தவும்.')))),
          const SizedBox(height: 20),
          FilledButton(onPressed: _busy ? null : _go, child: Padding(padding: const EdgeInsets.all(10), child: Text(_busy ? tr('One moment...', 'Sebentar...', '请稍候...', 'ஒரு நிமிடம்...') : tr('Sign in', 'Log masuk', '登录', 'உள்நுழை')))),
          const SizedBox(height: 10),
          FilledButton.tonalIcon(
            onPressed: _busy ? null : _scan,
            icon: const Icon(Icons.qr_code_scanner, size: 28),
            label: Padding(padding: const EdgeInsets.all(10), child: Text(tr('Scan the QR code on your computer', 'Imbas kod QR pada komputer anda', '扫描电脑上的二维码', 'உங்கள் கணினியில் உள்ள QR குறியீட்டை ஸ்கேன் செய்யவும்'))),
          ),
          Padding(padding: const EdgeInsets.only(top: 4), child: Text(tr('On the computer: Account, LARIS on your phone, Show the QR code.', 'Pada komputer: Akaun, LARIS pada telefon anda, Tunjukkan kod QR.', '在电脑上：账户、手机上的 LARIS、显示二维码。', 'கணினியில்: கணக்கு, உங்கள் தொலைபேசியில் LARIS, QR குறியீட்டைக் காட்டு.'), style: t.textTheme.bodySmall)),
          const SizedBox(height: 10),
          TextButton(
            onPressed: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => PairPage(server: _own ? _server.text : defaultServer, onPaired: widget.onPaired))),
            child: Text(tr('I have a 9-digit pairing code', 'Saya ada kod pemasangan 9 digit', '我有 9 位配对码', 'என்னிடம் 9 இலக்க இணைக்கும் குறியீடு உள்ளது')),
          ),
        ]),
      ),
    );
  }
}

import 'dart:io' show Platform;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'accounts.dart';
import 'api.dart';
import 'keys.dart';
import 'main.dart';
import 'safety.dart';

/// What a QR code of LARIS asked for. The scanner in the app read it, or the phone's own camera did and the website's #/scan page handed it over (MainActivity.kt).
class Scan {
  const Scan(this.server, {this.signIn, this.pair, this.shop});
  final String server;
  final String? signIn, pair, shop;

  /// Null for an address this app would not talk to.
  static Scan? read(Map<String, String> m) {
    final server = cleanServer(m['at'] ?? '');
    return server == null ? null : Scan(server, signIn: m['s'], pair: m['p'], shop: m['l']);
  }
}

/// Opens the scanner. Returns what to tell the person when no code of LARIS came of it, or null.
Future<String?> scanCode() async {
  try {
    return await PhoneKeys.scan() ? null : tr('That is not a QR code this app can use. Scan the one LARIS shows on the computer.', 'Itu bukan kod QR yang boleh digunakan aplikasi ini. Imbas kod yang LARIS tunjukkan pada komputer.', '此应用无法使用该二维码。请扫描 LARIS 在电脑上显示的二维码。', 'இந்தச் செயலி பயன்படுத்தக்கூடிய QR குறியீடு அது அல்ல. கணினியில் LARIS காட்டும் குறியீட்டை ஸ்கேன் செய்யவும்.');
  } on PlatformException catch (e) {
    if (e.code != 'none') return tr('The scanner could not open. Check your connection and try again.', 'Pengimbas tidak dapat dibuka. Semak sambungan anda dan cuba lagi.', '无法打开扫描器。请检查网络后重试。', 'ஸ்கேனரைத் திறக்க முடியவில்லை. உங்கள் இணைப்பைச் சரிபார்த்து மீண்டும் முயலவும்.');
    await PhoneKeys.camera().catchError((_) {});
    if (Platform.isIOS) return tr('LARIS may not use the camera. Allow it in Settings, then scan again.', 'LARIS tidak dibenarkan menggunakan kamera. Benarkannya dalam Tetapan, kemudian imbas semula.', 'LARIS 没有使用相机的权限。请在“设置”中允许，然后重新扫描。', 'LARIS கேமராவைப் பயன்படுத்த அனுமதி இல்லை. அமைப்புகளில் அனுமதித்து, மீண்டும் ஸ்கேன் செய்யவும்.');
    return tr('This phone has no scanner for apps. Point its camera app at the QR code and tap the link that shows.', 'Telefon ini tiada pengimbas untuk aplikasi. Halakan aplikasi kamera pada kod QR dan tekan pautan yang muncul.', '此手机没有供应用使用的扫描器。请用相机对准二维码，再点按出现的链接。', 'இந்தத் தொலைபேசியில் செயலிகளுக்கான ஸ்கேனர் இல்லை. அதன் கேமராவை QR குறியீட்டை நோக்கிக் காட்டி, தோன்றும் இணைப்பைத் தட்டவும்.');
  }
}

/// "Chrome, Windows" from a browser's own long description of itself.
String browser(String agent) {
  String? first(Map<String, String> m) => m.entries.where((e) => agent.contains(e.key)).firstOrNull?.value;
  final parts = [
    first({'laris-desktop': 'LARIS Desktop', 'Edg/': 'Edge', 'OPR/': 'Opera', 'Firefox/': 'Firefox', 'Chrome/': 'Chrome', 'Safari/': 'Safari'}),
    first({'Android': 'Android', 'iPhone': 'iPhone', 'iPad': 'iPad', 'Windows': 'Windows', 'Mac OS': 'Mac', 'Linux': 'Linux'}),
  ].nonNulls;
  return parts.isEmpty ? agent : parts.join(', ');
}

/// Signs a computer in, or links another shop: which of the accounts on this phone, and is it really meant?
class ScanPage extends StatefulWidget {
  const ScanPage({super.key, required this.scan, required this.accounts, required this.onDone});
  final Scan scan;
  final List<Account> accounts; // only those that can do it; never empty
  final VoidCallback onDone;
  @override
  State<ScanPage> createState() => _ScanPageState();
}

class _ScanPageState extends State<ScanPage> {
  late Account _a = widget.accounts.first;
  ({String ip, String agent, bool elsewhere})? _computer;
  bool _busy = false, _here = false;
  String _error = '', _done = '';
  bool get _signIn => widget.scan.signIn != null;

  @override
  void initState() {
    super.initState();
    if (_signIn) _look();
  }

  Future<void> _run(Future<void> Function() f) async {
    setState(() { _busy = true; _error = ''; });
    try {
      await f();
    } on PlatformException catch (e) {
      _error = e.code == 'cancelled' ? '' : tr('Could not confirm. Try again.', 'Tidak dapat mengesahkan. Cuba lagi.', '无法确认，请再试一次。', 'உறுதிசெய்ய முடியவில்லை. மீண்டும் முயலவும்.');
    } on ApiError catch (e) {
      _error = e.serviceDown ? tr('Cannot reach the server. Check your connection.', 'Tidak dapat sambung ke pelayan. Semak sambungan anda.', '无法连接服务器，请检查网络。', 'சேவையகத்தை அடைய முடியவில்லை. உங்கள் இணைப்பைச் சரிபார்க்கவும்.') : e.message;
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _look() => _run(() async => _computer = await _a.api.scanned(widget.scan.signIn!));

  Future<void> _answer(bool yes) async {
    if (yes && !await sureOnThisPhone(context) || !mounted) return;
    await _run(() async {
    final ok = await _a.api.answerScan(widget.scan.signIn!, yes,
        title: yes ? tr('Sign in the computer', 'Log masuk pada komputer', '让电脑登录', 'கணினியை உள்நுழையச் செய்') : tr('Refuse', 'Tolak', '拒绝', 'மறு'), subtitle: tr('Confirm it is you', 'Sahkan ini anda', '请确认是您本人', 'இது நீங்கள்தான் என்பதை உறுதிசெய்யவும்'));
    _done = ok ? tr('Done. The computer is signed in.', 'Selesai. Komputer telah dilog masuk.', '完成，电脑已登录。', 'முடிந்தது. கணினி உள்நுழைந்துவிட்டது.') : tr('Refused. Nobody was signed in.', 'Ditolak. Tiada sesiapa dilog masuk.', '已拒绝，没有人登录。', 'மறுக்கப்பட்டது. யாரும் உள்நுழையவில்லை.');
    });
  }

  Future<void> _link() => _run(() async {
    final token = await _a.api.signIn(title: tr('Link this shop', 'Pautkan kedai ini', '连接此商店', 'இந்தக் கடையை இணை'), subtitle: _a.title);
    final r = await _a.api.post('/api/shops', token, {'supplier_link': '${widget.scan.server}/#/s/${widget.scan.shop}'});
    _done = tr('Linked. Orders from ${r['name']} are now in LARIS, under Orders from other LARIS shops.', 'Dipautkan. Pesanan daripada ${r['name']} kini ada dalam LARIS, di bawah Pesanan daripada kedai LARIS lain.', '已连接。来自 ${r['name']} 的订单现在会显示在 LARIS 的“来自其他 LARIS 商店的订单”。', 'இணைக்கப்பட்டது. ${r['name']} இன் ஆர்டர்கள் இப்போது LARIS இல், மற்ற LARIS கடைகளின் ஆர்டர்கள் என்பதன் கீழ் உள்ளன.');
  });

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final c = _computer;
    final ready = !_busy && (!_signIn || c != null && (!c.elsewhere || _here));
    return Scaffold(
        body: SafeArea(
          child: ListView(padding: const EdgeInsets.fromLTRB(20, 36, 20, 20), children: [
            Align(alignment: Alignment.centerLeft, child: Image.asset('assets/laris-mark.png', height: 48, semanticLabel: 'LARIS')),
            const SizedBox(height: 20),
            Text(_signIn ? tr('Sign in this computer?', 'Log masuk pada komputer ini?', '让这台电脑登录吗？', 'இந்தக் கணினியை உள்நுழையச் செய்யவா?') : tr('Link this shop?', 'Pautkan kedai ini?', '连接此商店吗？', 'இந்தக் கடையை இணைக்கவா?'), style: t.textTheme.headlineSmall),
            const SizedBox(height: 12),
            if (_done.isNotEmpty) ...[
              Semantics(liveRegion: true, child: Text(_done, style: t.textTheme.titleMedium)),
              const SizedBox(height: 20),
              FilledButton(onPressed: widget.onDone, child: Text(tr('Close', 'Tutup', '关闭', 'மூடு'))),
            ] else ...[
              if (_signIn && c != null) ListTile(contentPadding: EdgeInsets.zero, leading: const Icon(Icons.computer), title: Text(browser(c.agent)), subtitle: Text(tr('From ${c.ip}', 'Dari ${c.ip}', '来自 ${c.ip}', '${c.ip} இலிருந்து'))),
              if (!_signIn) Text(tr('Orders that shop sends you will be in your LARIS, and your delivery date goes back to them. Neither of you sees anything else.',
                  'Pesanan yang dihantar kedai itu akan ada dalam LARIS anda, dan tarikh hantar anda dihantar kembali. Tiada pihak melihat perkara lain.', '该商店发给您的订单会出现在您的 LARIS，您的交货日期会回传给他们。双方都看不到其他内容。', 'அந்தக் கடை உங்களுக்கு அனுப்பும் ஆர்டர்கள் உங்கள் LARIS இல் இருக்கும், உங்கள் விநியோகத் தேதி அவர்களுக்குத் திரும்பச் செல்லும். இருவரும் வேறு எதையும் பார்க்க முடியாது.')),
              const SizedBox(height: 12),
              Text(_signIn ? tr('It is signed in as:', 'Ia dilog masuk sebagai:', '登录的账户：', 'உள்நுழையும் கணக்கு:') : tr('Link it to:', 'Pautkan dengan:', '连接到：', 'இதனுடன் இணை:'), style: t.textTheme.titleSmall),
              RadioGroup<Account>(
                groupValue: _a,
                onChanged: (a) { if (!_busy && a != null) setState(() => _a = a); },
                child: Column(children: [for (final a in widget.accounts) widget.accounts.length == 1
                    ? ListTile(contentPadding: EdgeInsets.zero, title: Text(a.title), subtitle: Text(a.subtitle))
                    : RadioListTile<Account>(contentPadding: EdgeInsets.zero, value: a, title: Text(a.title), subtitle: Text(a.subtitle))]),
              ),
              if (_signIn) Text(tr('Only continue if you scanned the code from the screen in front of you. A code somebody sent you would sign them in as you.',
                  'Teruskan hanya jika anda mengimbas kod daripada skrin di hadapan anda. Kod yang dihantar orang lain akan melog masuk mereka sebagai anda.', '只有当您扫描的是眼前屏幕上的二维码时才继续。若是别人发给您的二维码，对方会以您的身份登录。', 'உங்கள் முன் உள்ள திரையிலிருந்து குறியீட்டை ஸ்கேன் செய்திருந்தால் மட்டும் தொடரவும். யாரோ அனுப்பிய குறியீடு அவர்களை உங்கள் பெயரில் உள்நுழையச் செய்யும்.')),
              if (c?.elsewhere ?? false) CheckboxListTile(
                contentPadding: EdgeInsets.zero, controlAffinity: ListTileControlAffinity.leading, value: _here, onChanged: _busy ? null : (v) => setState(() => _here = v ?? false),
                title: Text(tr('The computer is in front of me', 'Komputer itu di hadapan saya', '电脑就在我面前', 'கணினி என் முன்னால் உள்ளது')),
                subtitle: Text(tr('It is on another internet connection than this phone. That is normal when the phone uses mobile data.', 'Ia menggunakan sambungan internet lain daripada telefon ini. Ini biasa jika telefon menggunakan data mudah alih.', '它与这部手机使用不同的网络。手机使用移动数据时这是正常的。', 'அது இந்தத் தொலைபேசியை விட வேறு இணைய இணைப்பில் உள்ளது. தொலைபேசி மொபைல் டேட்டாவைப் பயன்படுத்தும்போது இது இயல்பானது.')),
              ),
              if (_error.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 14), child: Semantics(liveRegion: true, child: Text(_error, style: TextStyle(color: t.colorScheme.error)))),
              const SizedBox(height: 20),
              if (_signIn && c == null && !_busy)
                FilledButton(onPressed: _look, child: Text(tr('Try again', 'Cuba lagi', '重试', 'மீண்டும் முயல்க')))
              else
                FilledButton(onPressed: ready ? () => _signIn ? _answer(true) : _link() : null, child: Padding(padding: const EdgeInsets.all(8), child: Text(
                    _busy ? tr('One moment...', 'Sebentar...', '请稍候...', 'ஒரு நிமிடம்...') : _signIn ? tr('Sign in the computer', 'Log masuk pada komputer', '让电脑登录', 'கணினியை உள்நுழையச் செய்') : tr('Link this shop', 'Pautkan kedai ini', '连接此商店', 'இந்தக் கடையை இணை')))),
              const SizedBox(height: 6),
              TextButton(onPressed: _busy ? null : _signIn && c != null ? () => _answer(false) : widget.onDone, child: Text(_signIn && c != null ? tr('No, it was not me', 'Tidak, bukan saya', '不，不是我', 'இல்லை, அது நான் அல்ல') : tr('Cancel', 'Batal', '取消', 'ரத்து செய்'))),
            ],
          ]),
        ),
    );
  }
}

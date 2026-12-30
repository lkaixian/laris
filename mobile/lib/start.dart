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
          'Alamat itu tiada LARIS yang boleh log masuk aplikasi ini lagi. Kemas kini pelayan itu, atau guna kod pemasangan 9 digit daripadanya.');
    }
    final keys = await PhoneKeys.publicKeys(server);
    await prefs.setString('pending', server);
    await PhoneKeys.open('$server/#/connect?key=${keys.thumb}');
    return null;
  } on PlatformException {
    return needsLock();
  } on ApiError catch (e) {
    return e.serviceDown ? tr('Cannot reach that server. Check the address and your connection.', 'Tidak dapat sambung ke pelayan itu. Semak alamat dan sambungan anda.') : e.message;
  }
}

String needsLock() => Platform.isIOS
    ? tr('This iPhone needs a passcode before it can be used with LARIS.', 'iPhone ini perlu kod laluan sebelum boleh digunakan dengan LARIS.')
    : tr('This phone needs a screen lock (PIN, pattern or fingerprint) before it can be used with LARIS.', 'Telefon ini perlu kunci skrin (PIN, corak atau cap jari) sebelum boleh digunakan dengan LARIS.');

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
    if (server == null) return setState(() => _error = tr('Type the server address, starting with https://', 'Taip alamat pelayan, bermula dengan https://'));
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
      appBar: widget.adding ? AppBar(leading: widget.onBack == null ? null : BackButton(onPressed: widget.onBack), title: Text(tr('Add another account', 'Tambah akaun lain'))) : null,
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.fromLTRB(20, 36, 20, 20), children: [
          Align(alignment: Alignment.centerLeft, child: Image.asset('assets/laris-mark.png', height: 56, semanticLabel: 'LARIS')),
          const SizedBox(height: 20),
          Text(tr('Sign in to LARIS', 'Log masuk ke LARIS'), style: t.textTheme.headlineMedium),
          const SizedBox(height: 8),
          Text(tr('Your browser opens. Sign in there the way you always do, then press Connect this phone.', 'Pelayar anda dibuka. Log masuk di sana seperti biasa, kemudian tekan Sambungkan telefon ini.')),
          if (widget.adding) Padding(padding: const EdgeInsets.only(top: 8), child: Text(tr('If the browser is still signed in as someone else, press Use another account there.', 'Jika pelayar masih dilog masuk sebagai orang lain, tekan Guna akaun lain di sana.'))),
          const SizedBox(height: 20),
          SegmentedButton<bool>(
            segments: [
              ButtonSegment(value: false, label: const Text('LARIS Cloud')),
              ButtonSegment(value: true, label: Text(tr('Our own server', 'Pelayan sendiri'))),
            ],
            selected: {_own},
            showSelectedIcon: false,
            onSelectionChanged: (s) => setState(() { _own = s.first; _error = ''; }),
          ),
          const SizedBox(height: 14),
          if (_own)
            TextField(controller: _server, keyboardType: TextInputType.url, autocorrect: false, onSubmitted: (_) => _go(),
                decoration: InputDecoration(labelText: tr('Address of your LARIS server', 'Alamat pelayan LARIS anda'), hintText: 'https://laris.example.my', border: const OutlineInputBorder()))
          else
            Text(Uri.parse(defaultServer).host, style: t.textTheme.bodySmall),
          if (error.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 14), child: Semantics(liveRegion: true, child: Text(error, style: TextStyle(color: t.colorScheme.error))))
          else if (widget.server != null) Padding(padding: const EdgeInsets.only(top: 14), child: Semantics(liveRegion: true, child: Text(tr('Code scanned. Now press Sign in.', 'Kod telah diimbas. Sekarang tekan Log masuk.')))),
          const SizedBox(height: 20),
          FilledButton(onPressed: _busy ? null : _go, child: Padding(padding: const EdgeInsets.all(10), child: Text(_busy ? tr('One moment...', 'Sebentar...') : tr('Sign in', 'Log masuk')))),
          const SizedBox(height: 10),
          FilledButton.tonalIcon(
            onPressed: _busy ? null : _scan,
            icon: const Icon(Icons.qr_code_scanner, size: 28),
            label: Padding(padding: const EdgeInsets.all(10), child: Text(tr('Scan the QR code on your computer', 'Imbas kod QR pada komputer anda'))),
          ),
          Padding(padding: const EdgeInsets.only(top: 4), child: Text(tr('On the computer: Account, LARIS on your phone, Show the QR code.', 'Pada komputer: Akaun, LARIS pada telefon anda, Tunjukkan kod QR.'), style: t.textTheme.bodySmall)),
          const SizedBox(height: 10),
          TextButton(
            onPressed: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => PairPage(server: _own ? _server.text : defaultServer, onPaired: widget.onPaired))),
            child: Text(tr('I have a 9-digit pairing code', 'Saya ada kod pemasangan 9 digit')),
          ),
        ]),
      ),
    );
  }
}

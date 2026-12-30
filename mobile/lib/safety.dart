import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'keys.dart';
import 'main.dart';

/// What makes this phone easier to break into: 'rooted', 'developer' (developer options are on) or ''. Looked at when the app opens and each time it comes back.
/// Nothing of it leaves the phone.
final safety = ValueNotifier<String>('');

/// The warning above every page. It has no button to close it: it goes when the phone is in order again.
class PhoneGuard extends StatefulWidget {
  const PhoneGuard({super.key, required this.child});
  final Widget child;
  @override
  State<PhoneGuard> createState() => _PhoneGuardState();
}

class _PhoneGuardState extends State<PhoneGuard> with WidgetsBindingObserver {
  @override
  void initState() { super.initState(); WidgetsBinding.instance.addObserver(this); _look(); }
  @override
  void dispose() { WidgetsBinding.instance.removeObserver(this); super.dispose(); }
  @override
  void didChangeAppLifecycleState(AppLifecycleState s) { if (s == AppLifecycleState.resumed) _look(); }

  Future<void> _look() async {
    try { safety.value = await PhoneKeys.safety(); } on PlatformException catch (_) {} on MissingPluginException catch (_) {}
  }

  @override
  Widget build(BuildContext context) => ValueListenableBuilder(valueListenable: safety, child: widget.child, builder: (context, s, child) {
    final rooted = s == 'rooted';
    return Column(children: [
      if (s.isNotEmpty) Material(
        color: rooted ? const Color(0xFFA61B1B) : const Color(0xFFFFD66B),
        child: SafeArea(bottom: false, child: Padding(padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10), child: Row(children: [
          Icon(Icons.warning_amber_rounded, color: rooted ? Colors.white : Colors.black),
          const SizedBox(width: 12),
          Expanded(child: Text(
            rooted
                ? tr('This phone is rooted, so another app could act as you. Use LARIS on a phone that is not rooted.', 'Telefon ini telah di-root, jadi aplikasi lain boleh bertindak sebagai anda. Guna LARIS pada telefon yang tidak di-root.', '这部手机已被 root，其他应用可能冒充您操作。请在未被 root 的手机上使用 LARIS。', 'இந்தத் தொலைபேசி ரூட் செய்யப்பட்டுள்ளது, எனவே மற்றொரு செயலி உங்களைப் போல் செயல்படலாம். ரூட் செய்யப்படாத தொலைபேசியில் LARIS ஐப் பயன்படுத்தவும்.')
                : tr('Developer options are on, which makes this phone easier to break into. Turn them off in Android settings.', 'Pilihan pembangun dihidupkan, jadi telefon ini lebih mudah dicerobohi. Matikannya dalam tetapan Android.', '开发者选项已开启，手机更容易被入侵。请在 Android 设置中关闭。', 'டெவலப்பர் விருப்பங்கள் இயக்கத்தில் உள்ளன, இதனால் இந்தத் தொலைபேசிக்குள் எளிதில் ஊடுருவலாம். Android அமைப்புகளில் அவற்றை அணைக்கவும்.'),
            style: TextStyle(color: rooted ? Colors.white : Colors.black, fontWeight: FontWeight.w600))),
        ]))),
      ),
      Expanded(child: MediaQuery.removePadding(context: context, removeTop: s.isNotEmpty, child: child!)),
    ]);
  });
}

/// The extra question on a rooted phone before it lets anybody in. True: go on.
Future<bool> sureOnThisPhone(BuildContext context) async => safety.value != 'rooted' || await showDialog<bool>(
  context: context,
  builder: (c) => AlertDialog(
    icon: const Icon(Icons.warning_amber_rounded),
    title: Text(tr('Approve on a rooted phone?', 'Luluskan pada telefon yang di-root?', '要在已 root 的手机上批准吗？', 'ரூட் செய்யப்பட்ட தொலைபேசியில் அனுமதிக்கவா?')),
    content: Text(tr('Another app on this phone could have asked for this. Go on only if you are doing it yourself, right now.', 'Aplikasi lain pada telefon ini mungkin memintanya. Teruskan hanya jika anda sendiri yang melakukannya sekarang.', '这可能是手机上的其他应用发起的。只有当您本人此刻正在操作时才继续。', 'இந்தத் தொலைபேசியில் உள்ள மற்றொரு செயலி இதைக் கேட்டிருக்கலாம். இப்போது நீங்களே இதைச் செய்கிறீர்கள் என்றால் மட்டும் தொடரவும்.')),
    actions: [
      TextButton(onPressed: () => Navigator.pop(c, true), child: Text(tr('It is me, go on', 'Ini saya, teruskan', '是我本人，继续', 'இது நான்தான், தொடர்க'))),
      FilledButton(onPressed: () => Navigator.pop(c, false), child: Text(tr('Stop', 'Berhenti', '停止', 'நிறுத்து'))),
    ],
  ),
) == true;

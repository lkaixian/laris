import 'dart:async';

import 'package:flutter/material.dart';

import 'api.dart';
import 'desk.dart';
import 'main.dart';
import 'slip.dart';

/// Home: who waits for an answer and "Needs you" from the website's Home, with the same words and order (web/src/Home.tsx).
class Board extends StatefulWidget {
  const Board({super.key, required this.desk, required this.onTab});
  final Desk desk;
  final void Function(String tab) onTab;
  @override
  State<Board> createState() => _BoardState();
}

class _BoardState extends State<Board> {
  late Map<String, dynamic>? _d = widget.desk.seen['/api/dashboard'];
  String _problem = '';
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _load();
    _timer = Timer.periodic(const Duration(minutes: 1), (_) => _load());
  }

  @override
  void dispose() { _timer?.cancel(); super.dispose(); }

  Future<void> _load() async {
    if (!widget.desk.open || widget.desk.isAway) return;
    try {
      await Future.wait([
        widget.desk.countWaiting(), // its number shows by itself
        widget.desk.call('/api/dashboard').then((d) { if (mounted) setState(() { _d = d; _problem = ''; }); }),
      ]);
    } on ApiError catch (e) {
      if (mounted) setState(() => _problem = say(e));
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final (desk, d) = (widget.desk, _d);
    final items = [
      if (desk.waiting > 0) (n: desk.waiting, text: tr(desk.waiting == 1 ? 'customer waiting for an answer' : 'customers waiting for an answer', 'pelanggan menunggu jawapan', '位客户在等回复', 'வாடிக்கையாளர்கள் பதிலுக்குக் காத்திருக்கிறார்கள்'), page: 'inbox'),
      if (d != null) ...needsYou(d),
    ];
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Card(child: Padding(padding: const EdgeInsets.symmetric(vertical: 14), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Padding(padding: const EdgeInsets.symmetric(horizontal: 18), child: Text(tr('Needs you', 'Perlukan anda', '需要您处理', 'உங்கள் கவனம் தேவை'), style: t.textTheme.titleMedium)),
        if (_problem.isNotEmpty) Padding(padding: const EdgeInsets.fromLTRB(18, 6, 18, 0), child: Text(_problem, style: TextStyle(color: t.colorScheme.error)))
        else if (d == null || (items.isEmpty && desk.hasCustomers && !desk.seen.containsKey('/api/inbox'))) const Padding(padding: EdgeInsets.all(18), child: LinearProgressIndicator())
        else if (items.isEmpty) Padding(padding: const EdgeInsets.fromLTRB(18, 8, 18, 4), child: Text(tr('All clear. Nothing needs you right now.', 'Semua jelas. Tiada yang perlukan anda sekarang.', '全部处理完了，目前没有需要您处理的事。', 'எல்லாம் முடிந்தது. இப்போது உங்கள் கவனம் எதற்கும் தேவையில்லை.'))),
        for (final i in items)
          ListTile(
            leading: Text('${i.n}', style: t.textTheme.headlineSmall?.copyWith(color: t.colorScheme.primary, fontFeatures: const [FontFeature.tabularFigures()])),
            title: Text(i.text),
            trailing: Icon(tabOf(i.page, desk) != null ? Icons.chevron_right : Icons.open_in_new, size: 20),
            onTap: () { final tab = tabOf(i.page, desk); tab != null ? widget.onTab(tab) : desk.web(i.page); },
          ),
      ]))),
      if (desk.can('record_payments')) Card(clipBehavior: Clip.antiAlias, child: ListTile(
        contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 6),
        leading: Icon(Icons.receipt_long_outlined, color: t.colorScheme.primary),
        title: Text(tr('Photo of a payment slip', 'Gambar slip bayaran', '付款凭证照片', 'கட்டணச் சீட்டின் புகைப்படம்')),
        subtitle: Text(tr('LARIS reads the amount and finds the order. You check it.', 'LARIS membaca jumlah dan mencari pesanan. Anda menyemaknya.', 'LARIS 读取金额并找到订单，由您核对。', 'LARIS தொகையைப் படித்து ஆர்டரைக் கண்டுபிடிக்கும். நீங்கள் சரிபார்க்கவும்.')),
        onTap: () => photoOfSlip(context, desk),
      )),
      Padding(padding: const EdgeInsets.symmetric(horizontal: 6), child: Row(children: [
        Expanded(child: Text(tr('Signed in as ${desk.me?['name'] ?? ''}', 'Log masuk sebagai ${desk.me?['name'] ?? ''}', '已登录：${desk.me?['name'] ?? ''}', 'உள்நுழைந்தவர்: ${desk.me?['name'] ?? ''}'), style: t.textTheme.bodySmall)),
        TextButton(onPressed: () => desk.web(''), child: Text(tr('Open the website', 'Buka laman web', '打开网站', 'இணையதளத்தைத் திற'))),
      ])),
    ]);
  }
}

/// The tab of this app that has the page, or null when the website has it.
String? tabOf(String page, Desk desk) => switch (page.split('?').first) { 'inbox' when desk.hasCustomers => 'customers', 'jobs' when desk.hasJobs => 'jobs', _ => null };

/// Shown on every tab until the person has confirmed it is them.
class UnlockCard extends StatelessWidget {
  const UnlockCard({super.key, required this.desk});
  final Desk desk;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    return Card(child: Padding(padding: const EdgeInsets.all(18), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text(tr('Your business', 'Perniagaan anda', '您的生意', 'உங்கள் வணிகம்'), style: t.textTheme.titleMedium),
      const SizedBox(height: 4),
      Semantics(liveRegion: true, child: Text(desk.problem.isNotEmpty ? desk.problem : tr('Confirm it is you to see your customers, jobs and deliveries.', 'Sahkan ini anda untuk melihat pelanggan, kerja dan penghantaran anda.', '请确认是您本人，以查看客户、工单和送货。', 'உங்கள் வாடிக்கையாளர்கள், வேலைகள், விநியோகங்களைப் பார்க்க, இது நீங்கள்தான் என்பதை உறுதிசெய்யவும்.'), style: desk.problem.isNotEmpty ? TextStyle(color: t.colorScheme.error) : null)),
      const SizedBox(height: 12),
      FilledButton.icon(onPressed: desk.busy ? null : desk.unlock, icon: const Icon(Icons.fingerprint), label: Text(desk.busy ? tr('Signing in...', 'Sedang log masuk...', '正在登录...', 'உள்நுழைகிறது...') : tr('Unlock', 'Buka kunci', '解锁', 'திற'))),
    ])));
  }
}

List<({int n, String text, String page})> needsYou(Map<String, dynamic> d) {
  int n(String k) => d[k] is List ? (d[k] as List).length : (d[k] as num?)?.toInt() ?? 0;
  return [
    (n: n('enquiries_waiting'), text: tr(n('enquiries_waiting') == 1 ? 'customer is waiting for an answer' : 'customers are waiting for an answer', 'pelanggan menunggu jawapan', '位客户等待回复', 'வாடிக்கையாளர்கள் பதிலுக்குக் காத்திருக்கிறார்கள்'), page: 'inbox'),
    (n: n('drafts_waiting'), text: tr(n('drafts_waiting') == 1 ? 'quote to approve' : 'quotes to approve', 'sebut harga untuk diluluskan', '份报价待批准', 'மேற்கோள்கள் ஒப்புதலுக்குக் காத்திருக்கின்றன'), page: 'approvals'),
    (n: n('needs_review'), text: tr(n('needs_review') == 1 ? 'quote to review' : 'quotes to review', 'sebut harga untuk disemak', '份报价待审核', 'விலைப்புள்ளிகள் சரிபார்க்க வேண்டும்'), page: 'tracker/review'),
    (n: n('customer_replies'), text: tr(n('customer_replies') == 1 ? 'customer reply to record' : 'customer replies to record', 'balasan pelanggan untuk direkod', '条客户回复待记录', 'வாடிக்கையாளர் பதில்கள் பதிவு செய்ய வேண்டும்'), page: 'tracker'),
    (n: n('payments_to_check'), text: tr(n('payments_to_check') == 1 ? 'customer says they paid' : 'customers say they paid', 'pelanggan berkata sudah bayar', '位客户说已付款', 'வாடிக்கையாளர்கள் பணம் செலுத்தியதாகச் சொல்கிறார்கள்'), page: 'receivables'),
    (n: n('followups_pending'), text: tr(n('followups_pending') == 1 ? 'quote waiting for a reply' : 'quotes waiting for a reply', 'sebut harga menunggu balasan', '份报价在等回复', 'விலைப்புள்ளிகள் பதிலுக்குக் காத்திருக்கின்றன'), page: 'followups'),
    (n: n('jobs_overdue'), text: tr(n('jobs_overdue') == 1 ? 'job is overdue' : 'jobs are overdue', 'kerja lewat tempoh', '个工单已逾期', 'வேலைகள் தாமதமாகிவிட்டன'), page: 'jobs?overdue'),
    (n: n('readiness_open'), text: tr(n('readiness_open') == 1 ? 'JS-SEZ readiness check still open' : 'JS-SEZ readiness checks still open', 'semakan kesediaan JS-SEZ belum selesai', '项 JS-SEZ 就绪检查未完成', 'JS-SEZ தயார்நிலைச் சோதனைகள் இன்னும் முடியவில்லை'), page: 'readiness'),
  ].where((i) => i.n > 0).take(3).toList();
}

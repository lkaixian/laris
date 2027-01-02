import 'dart:async';

import 'package:flutter/material.dart';

import 'api.dart';
import 'desk.dart';
import 'main.dart';

/// Who asked and still waits for an answer (GET /api/inbox), the longest wait first; then those already answered.
class CustomersTab extends StatelessWidget {
  const CustomersTab({super.key, required this.desk});
  final Desk desk;

  @override
  Widget build(BuildContext context) => Feed(
    desk: desk, path: '/api/inbox',
    empty: tr('No open enquiries. New ones from your form, website, Telegram or WhatsApp appear here.', 'Tiada pertanyaan terbuka. Yang baharu daripada borang, laman web, Telegram atau WhatsApp anda muncul di sini.', '没有未处理的询价。来自表格、网站、Telegram 或 WhatsApp 的新询价会显示在这里。', 'திறந்த விசாரணைகள் இல்லை. உங்கள் படிவம், இணையதளம், Telegram அல்லது WhatsApp வழியாக வரும் புதியவை இங்கே தோன்றும்.'),
    build: (d, reload) {
      final all = byWait((d['enquiries'] as List).cast<Map<String, dynamic>>());
      final waiting = all.where((e) => e['responded_at'] == null).length;
      final t = Theme.of(context);
      Widget row(Map<String, dynamic> e) {
        final late = e['late'] == true, open = e['responded_at'] == null;
        return Card(clipBehavior: Clip.antiAlias, child: ListTile(
          contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 6),
          title: Text('${e['customer']}', style: const TextStyle(fontWeight: FontWeight.w600)),
          subtitle: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            if (e['text'] != null) Text('${e['text']}', maxLines: 2, overflow: TextOverflow.ellipsis),
            const SizedBox(height: 4),
            Text([channel(e['channel']), if (e['with_person'] == true) tr('Wants a person', 'Mahu bercakap dengan orang', '想找真人', 'ஒரு நபரிடம் பேச விரும்புகிறார்'), if (e['assignee'] != null) '${e['assignee']}', if (e['doc_no'] != null) '${e['doc_no']}'].join(' · '), style: t.textTheme.bodySmall),
          ]),
          trailing: open ? Text(ago((e['waiting_minutes'] as num).toInt()), style: TextStyle(color: late ? t.colorScheme.error : t.colorScheme.onSurface, fontWeight: late ? FontWeight.w700 : FontWeight.w500),
              semanticsLabel: tr('waiting ${ago((e['waiting_minutes'] as num).toInt())}', 'menunggu ${ago((e['waiting_minutes'] as num).toInt())}', '已等 ${ago((e['waiting_minutes'] as num).toInt())}', '${ago((e['waiting_minutes'] as num).toInt())} காத்திருக்கிறார்'))
            : Icon(Icons.check, color: t.colorScheme.primary, semanticLabel: tr('answered', 'dijawab', '已回复', 'பதிலளிக்கப்பட்டது')),
          onTap: () async { await Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => EnquiryPage(desk: desk, e: e))); await reload(); if (desk.open) await desk.countWaiting().catchError((_) {}, test: (e) => e is ApiError); },
        ));
      }
      return [
        if (waiting > 0) _Head(tr('Waiting for an answer', 'Menunggu jawapan', '等待回复', 'பதிலுக்குக் காத்திருக்கிறார்கள்')),
        for (final e in all.take(waiting)) row(e),
        if (all.length > waiting) _Head(tr('Answered, still open', 'Dijawab, masih terbuka', '已回复，未关闭', 'பதிலளித்தவை, இன்னும் திறந்துள்ளன')),
        for (final e in all.skip(waiting)) row(e),
      ];
    },
  );
}

/// Unanswered first, the longest wait on top; then the answered ones, newest first.
List<Map<String, dynamic>> byWait(List<Map<String, dynamic>> l) {
  int w(Map<String, dynamic> e) => (e['waiting_minutes'] as num).toInt();
  final open = l.where((e) => e['responded_at'] == null).toList()..sort((a, b) => w(b).compareTo(w(a)));
  return [...open, ...l.where((e) => e['responded_at'] != null)];
}

String channel(Object? c) => switch ('$c') { 'web' => tr('Website', 'Laman web', '网站', 'இணையதளம்'), 'whatsapp' => 'WhatsApp', 'telegram' => 'Telegram', 'email' => tr('E-mail', 'E-mel', '电邮', 'மின்னஞ்சல்'), 'phone' => tr('Phone', 'Telefon', '电话', 'தொலைபேசி'), final x => x };

class _Head extends StatelessWidget {
  const _Head(this.text);
  final String text;
  @override
  Widget build(BuildContext context) => Padding(padding: const EdgeInsets.fromLTRB(4, 4, 4, 10), child: Semantics(header: true, child: Text(text, style: Theme.of(context).textTheme.titleMedium)));
}

/// One later message of the chat: theirs on the left, ours on the right.
class _Said extends StatelessWidget {
  const _Said(this.m, this.customer);
  final Map<String, dynamic> m;
  final String customer;
  @override
  Widget build(BuildContext context) {
    final c = Theme.of(context).colorScheme, ours = m['direction'] == 'out';
    final at = DateTime.tryParse('${m['created_at']}')?.toLocal();
    String two(int n) => '$n'.padLeft(2, '0');
    return Align(alignment: ours ? Alignment.centerRight : Alignment.centerLeft, child: Container(
      margin: EdgeInsets.fromLTRB(ours ? 40 : 0, 0, ours ? 0 : 40, 8), padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(color: ours ? c.primaryContainer : c.surfaceContainerHighest, borderRadius: BorderRadius.circular(14)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text([ours ? tr('Your business', 'Perniagaan anda', '您的生意', 'உங்கள் வணிகம்') : customer, if (at != null) '${two(at.day)}/${two(at.month)} ${two(at.hour)}:${two(at.minute)}'].join(' · '), style: Theme.of(context).textTheme.bodySmall),
        SelectableText('${m['text'] ?? ''}', style: TextStyle(color: ours ? c.onPrimaryContainer : c.onSurface)),
      ]),
    ));
  }
}

/// What the customer filled in on a LARIS form, question by question with the pictures.
class _Form extends StatefulWidget {
  const _Form(this.desk, this.e);
  final Desk desk;
  final Map<String, dynamic> e;
  @override
  State<_Form> createState() => _FormState();
}

class _FormState extends State<_Form> {
  late final _pictures = [for (final p in ((widget.e['form_photos'] ?? []) as List).cast<Map<String, dynamic>>()) ('${p['label']}', widget.desk.picture('/api/forms/files/${p['id']}'))]; // asked for once

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context).textTheme;
    return Card(child: Padding(padding: const EdgeInsets.all(18), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text('${widget.e['form']}', style: t.titleMedium),
      for (final i in ((widget.e['form_items'] ?? []) as List).cast<Map<String, dynamic>>()) ...[
        const SizedBox(height: 12),
        Text('${i['label']}', style: t.labelLarge),
        SelectableText('${i['value']}'.isEmpty ? tr('Not filled in', 'Tidak diisi', '未填写', 'நிரப்பப்படவில்லை') : '${i['value']}', style: t.bodyLarge),
      ],
      for (final (label, bytes) in _pictures) ...[
        const SizedBox(height: 12),
        Text(label, style: t.labelLarge),
        const SizedBox(height: 6),
        FutureBuilder(future: bytes, builder: (_, s) => s.hasData
          ? ClipRRect(borderRadius: BorderRadius.circular(12), child: Image.memory(s.data!, height: 260, fit: BoxFit.contain, semanticLabel: label))
          : s.hasError ? Text(tr('The picture did not load. Open this enquiry again.', 'Gambar tidak dimuatkan. Buka pertanyaan ini semula.', '图片未能加载，请重新打开此询价。', 'படம் ஏற்றப்படவில்லை. இந்த விசாரணையை மீண்டும் திறக்கவும்.'))
          : const LinearProgressIndicator()),
      ],
    ])));
  }
}

class EnquiryPage extends StatefulWidget {
  const EnquiryPage({super.key, required this.desk, required this.e});
  final Desk desk;
  final Map<String, dynamic> e;
  @override
  State<EnquiryPage> createState() => _EnquiryPageState();
}

class _EnquiryPageState extends State<EnquiryPage> {
  late final Map<String, dynamic> e = {...widget.e};
  bool _busy = false, _drafting = false;
  final _answer = TextEditingController();
  Timer? _look;

  @override
  void initState() {
    super.initState();
    if (e['can_reply'] == true) _look = Timer.periodic(const Duration(seconds: 20), (_) => _reload().catchError((_) {}, test: (x) => x is ApiError)); // what the customer writes back
  }

  @override
  void dispose() {
    _look?.cancel();
    _answer.dispose();
    super.dispose();
  }

  Future<void> _reload() async {
    if (!widget.desk.open) return;
    final l = ((await widget.desk.call('/api/inbox'))['enquiries'] as List).cast<Map<String, dynamic>>();
    final now = l.where((x) => x['id'] == e['id']).firstOrNull;
    if (mounted && now != null) setState(() => e.addAll(now));
  }

  Future<void> _send() async {
    final text = _answer.text.trim();
    if (text.isEmpty) return;
    setState(() => _busy = true);
    final ok = await act(context, () => widget.desk.call('/api/inbox/${e['id']}/reply', body: {'text': text}), done: tr('Sent.', 'Dihantar.', '已发送。', 'அனுப்பப்பட்டது.'));
    if (ok) {
      _answer.clear();
      await _reload().catchError((_) {}, test: (x) => x is ApiError); // sent all the same
    }
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _do(Map<String, dynamic> body, String done, void Function() then) async {
    setState(() => _busy = true);
    final ok = await act(context, () => widget.desk.call('/api/inbox/${e['id']}', body: body), done: done);
    if (mounted) setState(() { _busy = false; if (ok) then(); });
  }

  Future<void> _draft() async {
    setState(() => _busy = _drafting = true);
    await act(context, () async {
      final d = await widget.desk.call('/api/inbox/${e['id']}/draft', body: {});
      e['doc_id'] = d['doc_id']; e['doc_no'] = d['doc_no'];
    });
    if (mounted) setState(() => _busy = _drafting = false);
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final open = e['responded_at'] == null;
    final wait = ago((e['waiting_minutes'] as num).toInt());
    return Scaffold(
      appBar: AppBar(title: Text('${e['customer']}', overflow: TextOverflow.ellipsis)),
      body: SafeArea(child: ListView(padding: const EdgeInsets.all(18), children: [
        Text('${channel(e['channel'])} · ${open ? tr('waiting $wait', 'menunggu $wait', '已等 $wait', '$wait காத்திருக்கிறார்') : tr('answered after $wait', 'dijawab selepas $wait', '$wait 后已回复', '$wait கழித்து பதிலளிக்கப்பட்டது')}', style: t.textTheme.bodyMedium?.copyWith(color: e['late'] == true ? t.colorScheme.error : null)),
        const SizedBox(height: 12),
        if (e['form'] != null) _Form(widget.desk, e)
        else Card(child: Padding(padding: const EdgeInsets.all(18), child: SelectableText('${e['text'] ?? tr('No text in this enquiry.', 'Tiada teks dalam pertanyaan ini.', '此询价没有文字内容。', 'இந்த விசாரணையில் உரை இல்லை.')}', style: t.textTheme.bodyLarge))),
        for (final m in ((e['thread'] ?? []) as List).cast<Map<String, dynamic>>()) _Said(m, '${e['customer']}'),
        if (e['can_reply'] == true) ...[
          const SizedBox(height: 8),
          if (e['with_person'] == true) Padding(padding: const EdgeInsets.only(bottom: 10), child: Text(tr('This customer is talking to you. LARIS does not answer them until you press I have answered them, or close the enquiry.', 'Pelanggan ini sedang bercakap dengan anda. LARIS tidak menjawab mereka sehingga anda menekan Saya telah menjawab, atau menutup pertanyaan.', '这位客户正在与您对话。在您按下“我已回复”或关闭询价之前，LARIS 不会回复他们。', 'இந்த வாடிக்கையாளர் உங்களிடம் பேசுகிறார். நீங்கள் “பதிலளித்தேன்” என்பதை அழுத்தும் வரை அல்லது விசாரணையை மூடும் வரை LARIS அவர்களுக்குப் பதிலளிக்காது.'), style: t.textTheme.bodySmall)),
          TextField(controller: _answer, enabled: !_busy, minLines: 2, maxLines: 6, maxLength: 2000, textCapitalization: TextCapitalization.sentences, onChanged: (_) => setState(() {}),
            decoration: InputDecoration(labelText: tr('Your answer, in their ${channel(e['channel'])} chat', 'Jawapan anda, dalam sembang ${channel(e['channel'])} mereka', '您的回复，发到对方的 ${channel(e['channel'])} 聊天', 'உங்கள் பதில், அவர்களின் ${channel(e['channel'])} அரட்டையில்'), alignLabelWithHint: true, border: const OutlineInputBorder())),
          const SizedBox(height: 8),
          FilledButton.icon(onPressed: _busy || _answer.text.trim().isEmpty ? null : _send, icon: const Icon(Icons.send_outlined), label: Text(tr('Send', 'Hantar', '发送', 'அனுப்பு'))),
          const SizedBox(height: 18),
        ],
        Wrap(spacing: 10, runSpacing: 6, children: reach(e['phone'] as String?, e['email'] as String?)),
        const SizedBox(height: 18),
        if (e['doc_id'] != null) FilledButton.icon(onPressed: () => widget.desk.web('doc/${e['doc_id']}'), icon: const Icon(Icons.open_in_new), label: Text(tr('Check ${e['doc_no']} and send it', 'Semak ${e['doc_no']} dan hantar', '核对 ${e['doc_no']} 并发送', '${e['doc_no']} ஐச் சரிபார்த்து அனுப்பு')))
        else if (e['status'] == 'new' && e['text'] != null) ...[
          FilledButton.icon(onPressed: _busy ? null : _draft, icon: const Icon(Icons.description_outlined), label: Text(_drafting ? tr('Reading the message...', 'Membaca mesej...', '正在阅读消息...', 'செய்தியைப் படிக்கிறது...') : tr('Make a draft quote', 'Buat draf sebut harga', '生成报价草稿', 'வரைவு விலைப்புள்ளி உருவாக்கு'))),
          const SizedBox(height: 6),
          Text(tr('LARIS reads the message and prices it with your own rules. Nothing is sent: you check it first.', 'LARIS membaca mesej dan menetapkan harga dengan peraturan anda sendiri. Tiada apa dihantar: anda menyemaknya dahulu.', 'LARIS 阅读消息并按您自己的规则定价。不会发送任何内容，由您先核对。', 'LARIS செய்தியைப் படித்து உங்கள் சொந்த விதிகளின்படி விலையிடும். எதுவும் அனுப்பப்படாது: முதலில் நீங்கள் சரிபார்க்கிறீர்கள்.'), style: t.textTheme.bodySmall),
        ],
        const Divider(height: 36),
        if (open || e['with_person'] == true) OutlinedButton(onPressed: _busy ? null : () => _do({'action': 'replied'}, tr('Marked as answered.', 'Ditanda sebagai dijawab.', '已标记为已回复。', 'பதிலளித்ததாகக் குறிக்கப்பட்டது.'), () { e['responded_at'] = 'now'; e['with_person'] = false; }), child: Text(tr('I have answered them', 'Saya telah menjawab', '我已回复', 'பதிலளித்தேன்'))),
        if (e['assigned_to'] != widget.desk.me?['id']) TextButton(onPressed: _busy ? null : () => _do({'assigned_to': widget.desk.me?['id']}, tr('This enquiry is yours now.', 'Pertanyaan ini milik anda sekarang.', '此询价现在由您负责。', 'இந்த விசாரணை இப்போது உங்களுடையது.'), () { e['assigned_to'] = widget.desk.me?['id']; e['assignee'] = widget.desk.me?['name']; }), child: Text(tr('I will take this one', 'Saya ambil yang ini', '由我来处理', 'இதை நான் பார்த்துக்கொள்கிறேன்'))),
        TextButton(onPressed: _busy ? null : () async { await _do({'action': 'close'}, tr('Enquiry closed.', 'Pertanyaan ditutup.', '询价已关闭。', 'விசாரணை மூடப்பட்டது.'), () => e['status'] = 'closed'); if (e['status'] == 'closed' && context.mounted) Navigator.of(context).pop(); }, child: Text(tr('Close this enquiry', 'Tutup pertanyaan ini', '关闭此询价', 'இந்த விசாரணையை மூடு'))),
      ])),
    );
  }
}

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
    empty: tr('No open enquiries. New ones from your form, website, Telegram or WhatsApp appear here.', 'Tiada pertanyaan terbuka. Yang baharu daripada borang, laman web, Telegram atau WhatsApp anda muncul di sini.'),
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
            Text([channel(e['channel']), if (e['with_person'] == true) tr('Wants a person', 'Mahu bercakap dengan orang'), if (e['assignee'] != null) '${e['assignee']}', if (e['doc_no'] != null) '${e['doc_no']}'].join(' · '), style: t.textTheme.bodySmall),
          ]),
          trailing: open ? Text(ago((e['waiting_minutes'] as num).toInt()), style: TextStyle(color: late ? t.colorScheme.error : t.colorScheme.onSurface, fontWeight: late ? FontWeight.w700 : FontWeight.w500),
              semanticsLabel: tr('waiting ${ago((e['waiting_minutes'] as num).toInt())}', 'menunggu ${ago((e['waiting_minutes'] as num).toInt())}'))
            : Icon(Icons.check, color: t.colorScheme.primary, semanticLabel: tr('answered', 'dijawab')),
          onTap: () async { await Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => EnquiryPage(desk: desk, e: e))); await reload(); if (desk.open) await desk.countWaiting().catchError((_) {}, test: (e) => e is ApiError); },
        ));
      }
      return [
        if (waiting > 0) _Head(tr('Waiting for an answer', 'Menunggu jawapan')),
        for (final e in all.take(waiting)) row(e),
        if (all.length > waiting) _Head(tr('Answered, still open', 'Dijawab, masih terbuka')),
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

String channel(Object? c) => switch ('$c') { 'web' => tr('Website', 'Laman web'), 'whatsapp' => 'WhatsApp', 'telegram' => 'Telegram', 'email' => tr('E-mail', 'E-mel'), 'phone' => tr('Phone', 'Telefon'), final x => x };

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
        Text([ours ? tr('Your business', 'Perniagaan anda') : customer, if (at != null) '${two(at.day)}/${two(at.month)} ${two(at.hour)}:${two(at.minute)}'].join(' · '), style: Theme.of(context).textTheme.bodySmall),
        SelectableText('${m['text'] ?? ''}', style: TextStyle(color: ours ? c.onPrimaryContainer : c.onSurface)),
      ]),
    ));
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
    final ok = await act(context, () => widget.desk.call('/api/inbox/${e['id']}/reply', body: {'text': text}), done: tr('Sent.', 'Dihantar.'));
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
        Text('${channel(e['channel'])} · ${open ? tr('waiting $wait', 'menunggu $wait') : tr('answered after $wait', 'dijawab selepas $wait')}', style: t.textTheme.bodyMedium?.copyWith(color: e['late'] == true ? t.colorScheme.error : null)),
        const SizedBox(height: 12),
        Card(child: Padding(padding: const EdgeInsets.all(18), child: SelectableText('${e['text'] ?? tr('No text in this enquiry.', 'Tiada teks dalam pertanyaan ini.')}', style: t.textTheme.bodyLarge))),
        for (final m in ((e['thread'] ?? []) as List).cast<Map<String, dynamic>>()) _Said(m, '${e['customer']}'),
        if (e['can_reply'] == true) ...[
          const SizedBox(height: 8),
          if (e['with_person'] == true) Padding(padding: const EdgeInsets.only(bottom: 10), child: Text(tr('This customer is talking to you. LARIS does not answer them until you press I have answered them, or close the enquiry.', 'Pelanggan ini sedang bercakap dengan anda. LARIS tidak menjawab mereka sehingga anda menekan Saya telah menjawab, atau menutup pertanyaan.'), style: t.textTheme.bodySmall)),
          TextField(controller: _answer, enabled: !_busy, minLines: 2, maxLines: 6, maxLength: 2000, textCapitalization: TextCapitalization.sentences, onChanged: (_) => setState(() {}),
            decoration: InputDecoration(labelText: tr('Your answer, in their ${channel(e['channel'])} chat', 'Jawapan anda, dalam sembang ${channel(e['channel'])} mereka'), alignLabelWithHint: true, border: const OutlineInputBorder())),
          const SizedBox(height: 8),
          FilledButton.icon(onPressed: _busy || _answer.text.trim().isEmpty ? null : _send, icon: const Icon(Icons.send_outlined), label: Text(tr('Send', 'Hantar'))),
          const SizedBox(height: 18),
        ],
        Wrap(spacing: 10, runSpacing: 6, children: reach(e['phone'] as String?, e['email'] as String?)),
        const SizedBox(height: 18),
        if (e['doc_id'] != null) FilledButton.icon(onPressed: () => widget.desk.web('doc/${e['doc_id']}'), icon: const Icon(Icons.open_in_new), label: Text(tr('Check ${e['doc_no']} and send it', 'Semak ${e['doc_no']} dan hantar')))
        else if (e['status'] == 'new' && e['text'] != null) ...[
          FilledButton.icon(onPressed: _busy ? null : _draft, icon: const Icon(Icons.description_outlined), label: Text(_drafting ? tr('Reading the message...', 'Membaca mesej...') : tr('Make a draft quote', 'Buat draf sebut harga'))),
          const SizedBox(height: 6),
          Text(tr('LARIS reads the message and prices it with your own rules. Nothing is sent: you check it first.', 'LARIS membaca mesej dan menetapkan harga dengan peraturan anda sendiri. Tiada apa dihantar: anda menyemaknya dahulu.'), style: t.textTheme.bodySmall),
        ],
        const Divider(height: 36),
        if (open || e['with_person'] == true) OutlinedButton(onPressed: _busy ? null : () => _do({'action': 'replied'}, tr('Marked as answered.', 'Ditanda sebagai dijawab.'), () { e['responded_at'] = 'now'; e['with_person'] = false; }), child: Text(tr('I have answered them', 'Saya telah menjawab'))),
        if (e['assigned_to'] != widget.desk.me?['id']) TextButton(onPressed: _busy ? null : () => _do({'assigned_to': widget.desk.me?['id']}, tr('This enquiry is yours now.', 'Pertanyaan ini milik anda sekarang.'), () { e['assigned_to'] = widget.desk.me?['id']; e['assignee'] = widget.desk.me?['name']; }), child: Text(tr('I will take this one', 'Saya ambil yang ini'))),
        TextButton(onPressed: _busy ? null : () async { await _do({'action': 'close'}, tr('Enquiry closed.', 'Pertanyaan ditutup.'), () => e['status'] = 'closed'); if (e['status'] == 'closed' && context.mounted) Navigator.of(context).pop(); }, child: Text(tr('Close this enquiry', 'Tutup pertanyaan ini'))),
      ])),
    );
  }
}

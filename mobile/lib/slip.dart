import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'api.dart';
import 'desk.dart';
import 'keys.dart';
import 'main.dart';

/// Camera or gallery, then the reading, then a page to check it. Nothing is recorded before the person presses Record.
Future<void> photoOfSlip(BuildContext context, Desk desk) async {
  final camera = await showModalBottomSheet<bool>(context: context, showDragHandle: true, builder: (c) => SafeArea(child: Column(mainAxisSize: MainAxisSize.min, children: [
    ListTile(leading: const Icon(Icons.photo_camera_outlined), title: Text(tr('Take a photo', 'Ambil gambar', '拍照', 'புகைப்படம் எடு')), onTap: () => Navigator.pop(c, true)),
    ListTile(leading: const Icon(Icons.photo_library_outlined), title: Text(tr('Choose from the gallery', 'Pilih daripada galeri', '从相册选择', 'கேலரியிலிருந்து தேர்ந்தெடு')), onTap: () => Navigator.pop(c, false)),
  ])));
  if (camera == null || !context.mounted) return;
  await act(context, () async {
    final photo = await PhoneKeys.photo(camera: camera);
    if (photo == null || !context.mounted) return;
    await Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => SlipPage(desk: desk, photo: photo)));
  });
}

class SlipPage extends StatefulWidget {
  const SlipPage({super.key, required this.desk, required this.photo});
  final Desk desk;
  final Uint8List photo;
  @override
  State<SlipPage> createState() => _SlipPageState();
}

class _SlipPageState extends State<SlipPage> {
  final _amount = TextEditingController(), _ref = TextEditingController();
  final _key = 'phone-${DateTime.now().microsecondsSinceEpoch}'; // the same payment pressed twice is recorded once
  Map<String, dynamic>? _slip;
  List<Map<String, dynamic>> _jobs = [];
  String? _job;
  String? _purpose; // never guessed: a deposit booked as the balance is hard to notice
  String _method = 'transfer', _problem = '';
  DateTime _on = DateTime.now();
  bool _reading = true, _busy = false;

  @override
  void initState() { super.initState(); _read(); }

  @override
  void dispose() { _amount.dispose(); _ref.dispose(); super.dispose(); }

  Future<void> _read() async {
    try {
      _jobs = ((await widget.desk.call('/api/jobs?limit=500'))['items'] as List).cast<Map<String, dynamic>>();
    } on ApiError catch (e) {
      _problem = say(e);
    }
    try {
      final s = await widget.desk.call('/api/payments/propose-from-slip', image: widget.photo);
      _slip = s;
      if (s['amount'] != null) _amount.text = '${s['amount']}';
      if (s['reference'] != null) _ref.text = '${s['reference']}';
      final d = DateTime.tryParse('${s['paid_on']}');
      if (d != null && !d.isAfter(DateTime.now())) _on = d;
      if (_jobs.any((j) => j['id'] == s['matched_job_id'])) _job = s['matched_job_id'] as String;
    } on ApiError catch (e) {
      _problem = say(e); // the fields stay open: it can be typed
    }
    if (mounted) setState(() => _reading = false);
  }

  Future<void> _record() async {
    final a = double.tryParse(_amount.text.trim());
    if (_job == null) return setState(() => _problem = tr('Choose the order this pays for.', 'Pilih pesanan yang dibayar.', '请选择这笔付款对应的订单。', 'இந்தப் பணம் எந்த ஆர்டருக்கு என்பதைத் தேர்ந்தெடுக்கவும்.'));
    if (a == null || a <= 0) return setState(() => _problem = tr('Type the amount in RM.', 'Taip jumlah dalam RM.', '请输入金额（RM）。', 'தொகையை RM இல் தட்டச்சு செய்யவும்.'));
    if (_purpose == null) return setState(() => _problem = tr('Choose Deposit or Balance.', 'Pilih Deposit atau Baki.', '请选择订金或余额。', 'முன்பணம் அல்லது மீதி என்பதைத் தேர்ந்தெடுக்கவும்.'));
    setState(() { _busy = true; _problem = ''; });
    final nav = Navigator.of(context), m = ScaffoldMessenger.of(context);
    try {
      final s = _slip;
      final r = await widget.desk.call('/api/jobs/$_job/payments', body: {
        'amount': a.toStringAsFixed(2), 'method': _method, if (_ref.text.trim().isNotEmpty) 'reference': _ref.text.trim(), 'paid_on': iso(_on), 'purpose': _purpose, 'idempotency_key': _key,
        if (s != null) 'extraction': {for (final k in ['amount', 'paid_on', 'reference', 'payer', 'confidence']) k: s[k]}});
      m.showSnackBar(SnackBar(content: Text(tr('Recorded. Receipt ${(r['receipt'] as Map?)?['doc_no'] ?? ''}', 'Direkod. Resit ${(r['receipt'] as Map?)?['doc_no'] ?? ''}', '已记录。收据 ${(r['receipt'] as Map?)?['doc_no'] ?? ''}', 'பதிவு செய்யப்பட்டது. ரசீது ${(r['receipt'] as Map?)?['doc_no'] ?? ''}'))));
      nav.pop();
    } on ApiError catch (e) {
      if (mounted) setState(() { _busy = false; _problem = say(e); });
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    const line = OutlineInputBorder();
    return Scaffold(
      appBar: AppBar(title: Text(tr('Payment slip', 'Slip bayaran', '付款凭证', 'கட்டணச் சீட்டு'))),
      body: SafeArea(child: ListView(padding: const EdgeInsets.all(18), children: [
        ClipRRect(borderRadius: BorderRadius.circular(12), child: Image.memory(widget.photo, height: 220, fit: BoxFit.contain, semanticLabel: tr('Your photo of the slip', 'Gambar slip anda', '您的凭证照片', 'உங்கள் சீட்டின் புகைப்படம்'))),
        const SizedBox(height: 14),
        if (_reading) Row(children: [const SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2)), const SizedBox(width: 12), Expanded(child: Text(tr('Reading the slip...', 'Membaca slip...', '正在读取凭证...', 'சீட்டைப் படிக்கிறது...')))])
        else ...[
          if (_slip != null) Text(tr('A slip is not proof of money received. Check your bank first.', 'Slip bukan bukti wang diterima. Semak bank anda dahulu.', '凭证不代表款项已到账。请先查看您的银行。', 'சீட்டு என்பது பணம் வந்ததற்கான சான்று அல்ல. முதலில் உங்கள் வங்கியைச் சரிபார்க்கவும்.'), style: const TextStyle(fontWeight: FontWeight.w600)),
          if (_slip?['payer'] != null) Text(tr('From ${_slip!['payer']}', 'Daripada ${_slip!['payer']}', '来自 ${_slip!['payer']}', '${_slip!['payer']} இடமிருந்து')),
          const SizedBox(height: 14),
          DropdownButtonFormField<String>(initialValue: _job, isExpanded: true, decoration: InputDecoration(labelText: tr('Order', 'Pesanan', '订单', 'ஆர்டர்'), border: line),
            items: [for (final j in _jobs) DropdownMenuItem(value: '${j['id']}', child: Text('${j['label']}${j['customer'] == null ? '' : ', ${j['customer']}'}', overflow: TextOverflow.ellipsis))], onChanged: (v) => setState(() => _job = v)),
          const SizedBox(height: 12),
          TextField(controller: _amount, keyboardType: const TextInputType.numberWithOptions(decimal: true), inputFormatters: [FilteringTextInputFormatter.allow(RegExp(r'[0-9.]'))], decoration: InputDecoration(labelText: tr('Amount (RM)', 'Jumlah (RM)', '金额（RM）', 'தொகை (RM)'), border: line)),
          const SizedBox(height: 12),
          OutlinedButton.icon(icon: const Icon(Icons.event_outlined), label: Text(tr('Paid on ${day(_on)} ${_on.year}', 'Dibayar pada ${day(_on)} ${_on.year}', '付款日期：${_on.year}年${day(_on)}', 'செலுத்திய தேதி: ${day(_on)} ${_on.year}')),
            onPressed: () async { final d = await showDatePicker(context: context, initialDate: _on, firstDate: DateTime(_on.year - 2), lastDate: DateTime.now()); if (d != null && mounted) setState(() => _on = d); }),
          const SizedBox(height: 12),
          TextField(controller: _ref, maxLength: 100, decoration: InputDecoration(labelText: tr('Reference (optional)', 'Rujukan (pilihan)', '参考号（选填）', 'குறிப்பு எண் (விருப்பம்)'), border: line, counterText: '')),
          const SizedBox(height: 12),
          SegmentedButton<String>(segments: [ButtonSegment(value: 'deposit', label: Text(tr('Deposit', 'Deposit', '订金', 'முன்பணம்'))), ButtonSegment(value: 'balance', label: Text(tr('Balance', 'Baki', '余额', 'மீதி')))], selected: {?_purpose}, emptySelectionAllowed: true, onSelectionChanged: (s) => setState(() => _purpose = s.firstOrNull)),
          const SizedBox(height: 8),
          SegmentedButton<String>(segments: [ButtonSegment(value: 'transfer', label: Text(tr('Transfer', 'Pindahan', '转账', 'வங்கி'))), const ButtonSegment(value: 'duitnow', label: Text('DuitNow')), ButtonSegment(value: 'cash', label: Text(tr('Cash', 'Tunai', '现金', 'ரொக்கம்')))], selected: {_method}, onSelectionChanged: (s) => setState(() => _method = s.first)),
          const SizedBox(height: 18),
          FilledButton(onPressed: _busy ? null : _record, child: Padding(padding: const EdgeInsets.all(8), child: Text(_busy ? tr('Saving...', 'Menyimpan...', '正在保存...', 'சேமிக்கிறது...') : tr('Record this payment', 'Rekod bayaran ini', '记录这笔付款', 'இந்தக் கட்டணத்தைப் பதிவு செய்')))),
          const SizedBox(height: 6),
          Text(tr('LARIS writes it down and makes the receipt. It does not move money.', 'LARIS merekodkannya dan membuat resit. Ia tidak memindahkan wang.', 'LARIS 只做记录并生成收据，不会转移款项。', 'LARIS இதைப் பதிவு செய்து ரசீதை உருவாக்கும். அது பணத்தை நகர்த்தாது.'), style: t.textTheme.bodySmall),
        ],
        if (_problem.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 12), child: Semantics(liveRegion: true, child: Text(_problem, style: TextStyle(color: t.colorScheme.error)))),
      ])),
    );
  }
}

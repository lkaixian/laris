import 'dart:convert';
import 'dart:ui' as ui;

import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';

import 'api.dart';
import 'desk.dart';
import 'main.dart';

/// Today's stops: orders with a delivery order nobody has signed for (GET /api/route), in the order set on the website.
class DeliveriesTab extends StatelessWidget {
  const DeliveriesTab({super.key, required this.desk});
  final Desk desk;

  /// The unsigned delivery orders of one stop. An older server names them without ids; the order's page has those.
  Future<List<Map<String, dynamic>>> _papers(Map<String, dynamic> stop) async {
    if (stop['docs'] is List) return (stop['docs'] as List).cast();
    final c = await desk.call('/api/jobs/${stop['job_id']}/chain');
    return (c['delivery_orders'] as List).cast<Map<String, dynamic>>().where((d) => d['status'] == 'issued').toList();
  }

  Future<void> _sign(BuildContext context, Map<String, dynamic> stop) async {
    final nav = Navigator.of(context);
    await act(context, () async {
      final papers = await _papers(stop);
      if (papers.isEmpty) throw ApiError('none', tr('Nothing left to sign here. Pull down to refresh.', 'Tiada lagi untuk ditandatangani. Tarik ke bawah untuk muat semula.', '这里没有需要签收的了。下拉刷新。', 'இங்கே கையொப்பமிட எதுவும் மீதமில்லை. புதுப்பிக்கக் கீழே இழுக்கவும்.'), 409);
      for (final p in papers) {
        final link = await desk.call('/api/deal-docs/${p['id']}/delivery-link', body: {});
        final token = '${link['url']}'.split('/').last;
        final signed = await nav.push<bool>(MaterialPageRoute(builder: (_) => SignPage(api: desk.api, token: token, paper: '${p['doc_no']}')));
        if (signed != true) return;
      }
    });
  }

  @override
  Widget build(BuildContext context) => Feed(
    desk: desk, path: '/api/route',
    empty: tr('Nothing to deliver. An order appears here once its delivery order is issued.', 'Tiada penghantaran. Pesanan muncul di sini selepas pesanan penghantarannya dikeluarkan.', '没有需要送的货。开出送货单后，订单会显示在这里。', 'விநியோகிக்க எதுவும் இல்லை. டெலிவரி ஆணை வழங்கப்பட்டதும் ஆர்டர் இங்கே தோன்றும்.'),
    build: (d, reload) {
      final t = Theme.of(context);
      final stops = (d['items'] as List).cast<Map<String, dynamic>>();
      final whole = wholeRoute([for (final s in stops) if (s['address'] != null) '${s['address']}']);
      return [
        if (whole != null) Padding(padding: const EdgeInsets.only(bottom: 14), child: OutlinedButton.icon(onPressed: () => go(whole), icon: const Icon(Icons.route_outlined), label: Text(tr('Whole route in Maps', 'Laluan penuh dalam Maps', '在地图中查看整条路线', 'முழுப் பாதையையும் வரைபடத்தில் காட்டு')))),
        for (final (i, s) in stops.indexed) Card(child: Padding(padding: const EdgeInsets.all(18), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text('${i + 1}. ${s['customer'] ?? s['label']}', style: t.textTheme.titleSmall?.copyWith(fontSize: 16)),
          const SizedBox(height: 2),
          Text('${s['address'] ?? tr('No address saved for this customer', 'Tiada alamat disimpan untuk pelanggan ini', '此客户没有保存地址', 'இந்த வாடிக்கையாளருக்கு முகவரி சேமிக்கப்படவில்லை')}'),
          Text('${s['delivery_orders']}', style: t.textTheme.bodySmall),
          const SizedBox(height: 10),
          Wrap(spacing: 10, runSpacing: 4, children: [
            if (s['address'] != null) OutlinedButton.icon(onPressed: () => go('https://www.google.com/maps/search/?api=1&query=${Uri.encodeComponent('${s['address']}')}'), icon: const Icon(Icons.place_outlined), label: Text(tr('Map', 'Peta', '地图', 'வரைபடம்'))),
            ...reach(s['phone'] as String?),
          ]),
          const SizedBox(height: 8),
          FilledButton.icon(onPressed: () async { await _sign(context, s); await reload(); }, icon: const Icon(Icons.draw_outlined), label: Text(tr('Customer signs here', 'Pelanggan tandatangan di sini', '客户在此签名', 'வாடிக்கையாளர் இங்கே கையொப்பமிடலாம்'))),
        ]))),
      ];
    },
  );
}

String? wholeRoute(List<String> stops) {
  final a = stops.take(10).map(Uri.encodeComponent).toList();
  return a.length < 2 ? null : 'https://www.google.com/maps/dir/?api=1&destination=${a.last}&waypoints=${a.take(a.length - 1).join('%7C')}';
}

/// The phone is handed to the customer: what arrived, their name, and a signature with a finger. It is the same record as the link they could open
/// on their own phone, so the same words apply.
class SignPage extends StatefulWidget {
  const SignPage({super.key, required this.api, required this.token, required this.paper});
  final Api api;
  final String token, paper;
  @override
  State<SignPage> createState() => _SignPageState();
}

class _SignPageState extends State<SignPage> {
  final _name = TextEditingController(), _wrong = TextEditingController();
  final _ink = <List<Offset>>[];
  Size _pad = Size.zero;
  Map<String, dynamic>? _d;
  String _problem = '';
  bool _agree = false, _busy = false;

  @override
  void initState() { super.initState(); _load(); }

  @override
  void dispose() { _name.dispose(); _wrong.dispose(); super.dispose(); }

  Future<void> _load() async {
    setState(() => _problem = '');
    try {
      final d = await widget.api.delivery(widget.token);
      if (mounted) setState(() => _d = d);
    } on ApiError catch (e) {
      if (mounted) setState(() => _problem = say(e));
    }
  }

  Future<void> _send() async {
    final missing = _name.text.trim().length < 2 ? tr('Type the full name of the person receiving.', 'Taip nama penuh orang yang menerima.', '请输入收货人的全名。', 'பெறுபவரின் முழுப் பெயரைத் தட்டச்சு செய்யவும்.')
        : _ink.isEmpty ? tr('Sign in the box with a finger.', 'Tandatangan dalam kotak dengan jari.', '请用手指在框内签名。', 'பெட்டியில் விரலால் கையொப்பமிடவும்.')
        : !_agree ? tr('Tick the box to confirm.', 'Tandakan kotak untuk mengesahkan.', '请勾选以确认。', 'உறுதிசெய்ய பெட்டியில் குறியிடவும்.') : '';
    if (missing.isNotEmpty) return setState(() => _problem = missing);
    setState(() { _busy = true; _problem = ''; });
    final nav = Navigator.of(context), m = ScaffoldMessenger.of(context);
    try {
      await widget.api.signDelivery(widget.token, {
        'name': _name.text.trim(), 'agree': true, if (_wrong.text.trim().isNotEmpty) 'problems': _wrong.text.trim(),
        'mark': 'data:image/png;base64,${base64Encode(await inkPng(_ink, _pad))}'});
      m.showSnackBar(SnackBar(content: Text(tr('${widget.paper} is signed.', '${widget.paper} telah ditandatangani.', '${widget.paper} 已签收。', '${widget.paper} கையொப்பமிடப்பட்டது.'))));
      nav.pop(true);
    } on ApiError catch (e) {
      if (mounted) setState(() { _busy = false; _problem = say(e); });
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final paper = _d?['delivery_order'] as Map<String, dynamic>?;
    return Scaffold(
      appBar: AppBar(title: Text(widget.paper)),
      body: SafeArea(child: paper == null
        ? Center(child: Padding(padding: const EdgeInsets.all(24), child: _problem.isEmpty ? const CircularProgressIndicator() : Column(mainAxisSize: MainAxisSize.min, children: [Text(_problem, textAlign: TextAlign.center, style: TextStyle(color: t.colorScheme.error)), const SizedBox(height: 10), OutlinedButton(onPressed: _load, child: Text(tr('Try again', 'Cuba lagi', '重试', 'மீண்டும் முயல்க')))])))
        : ListView(padding: const EdgeInsets.all(18), children: [
            Text(tr('From ${(_d!['issuer'] as Map)['name']}', 'Daripada ${(_d!['issuer'] as Map)['name']}', '来自 ${(_d!['issuer'] as Map)['name']}', '${(_d!['issuer'] as Map)['name']} இடமிருந்து'), style: t.textTheme.titleMedium),
            const SizedBox(height: 8),
            for (final l in (paper['lines'] as List)) Padding(padding: const EdgeInsets.symmetric(vertical: 4), child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [Expanded(child: Text('${l['description']}')), const SizedBox(width: 12), Text('${l['qty']} ${l['uom'] ?? ''}'.trim(), style: const TextStyle(fontWeight: FontWeight.w600))])),
            const SizedBox(height: 14),
            TextField(controller: _name, textCapitalization: TextCapitalization.words, maxLength: 80, decoration: InputDecoration(labelText: tr('Name of the person receiving', 'Nama orang yang menerima', '收货人姓名', 'பெறுபவரின் பெயர்'), border: const OutlineInputBorder(), counterText: '')),
            const SizedBox(height: 12),
            TextField(controller: _wrong, maxLength: 300, maxLines: null, decoration: InputDecoration(labelText: tr('Anything missing or damaged? (optional)', 'Ada yang hilang atau rosak? (pilihan)', '有缺少或损坏吗？（选填）', 'ஏதேனும் குறைவாக அல்லது சேதமாக உள்ளதா? (விருப்பம்)'), border: const OutlineInputBorder(), counterText: '')),
            const SizedBox(height: 16),
            Row(children: [Expanded(child: Text(tr('Signature', 'Tandatangan', '签名', 'கையொப்பம்'), style: t.textTheme.titleSmall)), TextButton(onPressed: _ink.isEmpty ? null : () => setState(_ink.clear), child: Text(tr('Clear', 'Padam', '清除', 'அழி')))]),
            LayoutBuilder(builder: (_, box) {
              _pad = Size(box.maxWidth, box.maxWidth / 2);
              Offset p(Offset o) => Offset(o.dx.clamp(0, _pad.width), o.dy.clamp(0, _pad.height));
              return Semantics(label: tr('Box to sign in with a finger', 'Kotak untuk tandatangan dengan jari', '用手指签名的框', 'விரலால் கையொப்பமிடும் பெட்டி'), child: RawGestureDetector(
                // the finger belongs to the box at once, or a stroke down would scroll the page
                gestures: {EagerGestureRecognizer: GestureRecognizerFactoryWithHandlers<EagerGestureRecognizer>(EagerGestureRecognizer.new, (_) {})},
                child: Listener(
                onPointerDown: (d) => setState(() => _ink.add([p(d.localPosition)])),
                onPointerMove: (d) => setState(() => _ink.last.add(p(d.localPosition))),
                child: Container(width: _pad.width, height: _pad.height, decoration: BoxDecoration(color: Colors.white, border: Border.all(color: t.colorScheme.outline), borderRadius: BorderRadius.circular(12)), child: CustomPaint(painter: InkPainter(_ink, _ink.fold(0, (n, s) => n + s.length)))))));
            }),
            CheckboxListTile(contentPadding: EdgeInsets.zero, controlAffinity: ListTileControlAffinity.leading, value: _agree, onChanged: (v) => setState(() { _agree = v ?? false; _problem = ''; }), title: Text(tr('I received these goods', 'Saya telah menerima barang ini', '我已收到这些货物', 'இந்தப் பொருட்களை நான் பெற்றேன்'))),
            Text('${_d!['notice'] ?? ''}', style: t.textTheme.bodySmall),
            if (_problem.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 12), child: Semantics(liveRegion: true, child: Text(_problem, style: TextStyle(color: t.colorScheme.error)))),
            const SizedBox(height: 14),
            FilledButton(onPressed: _busy ? null : _send, child: Padding(padding: const EdgeInsets.all(8), child: Text(_busy ? tr('Saving...', 'Menyimpan...', '正在保存...', 'சேமிக்கிறது...') : tr('Sign', 'Tandatangan', '签名', 'கையொப்பமிடு')))),
          ])),
    );
  }
}

class InkPainter extends CustomPainter {
  InkPainter(this.ink, this.points);
  final List<List<Offset>> ink;
  final int points; // the list changes in place: the count says when to paint again

  @override
  void paint(Canvas canvas, Size size) => drawInk(canvas, ink, 1);
  @override
  bool shouldRepaint(InkPainter old) => old.points != points;
}

void drawInk(Canvas canvas, List<List<Offset>> ink, double k) {
  final pen = Paint()..color = const Color(0xFF101114)..strokeWidth = 2.6 * k..strokeCap = StrokeCap.round..style = PaintingStyle.stroke;
  for (final s in ink) {
    if (s.length == 1) { canvas.drawPoints(ui.PointMode.points, [s.first * k], pen); continue; }
    final p = Path()..moveTo(s.first.dx * k, s.first.dy * k);
    for (final o in s.skip(1)) { p.lineTo(o.dx * k, o.dy * k); }
    canvas.drawPath(p, pen);
  }
}

/// The signature as a PNG of 600 by 300, the largest the server takes.
Future<List<int>> inkPng(List<List<Offset>> ink, Size pad) async {
  final r = ui.PictureRecorder();
  drawInk(Canvas(r), ink, 600 / pad.width);
  final image = await r.endRecording().toImage(600, 300);
  return (await image.toByteData(format: ui.ImageByteFormat.png))!.buffer.asUint8List();
}

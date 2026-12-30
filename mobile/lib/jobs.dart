import 'package:flutter/material.dart';

import 'desk.dart';
import 'main.dart';

/// The work of this week (GET /api/jobs/agenda): late, today, coming, and without a date. Prices are left out on purpose: a phone lies open on a bench.
class JobsTab extends StatefulWidget {
  const JobsTab({super.key, required this.desk});
  final Desk desk;
  @override
  State<JobsTab> createState() => _JobsTabState();
}

class _JobsTabState extends State<JobsTab> {
  bool _mine = false;

  @override
  Widget build(BuildContext context) {
    final now = DateTime.now();
    return Column(children: [
      Padding(padding: const EdgeInsets.fromLTRB(16, 12, 16, 0), child: SizedBox(width: double.infinity, child: SegmentedButton<bool>(
        segments: [ButtonSegment(value: false, label: Text(tr('Everyone', 'Semua orang', '所有人', 'அனைவரும்'))), ButtonSegment(value: true, label: Text(tr('Mine', 'Saya', '我的', 'என்னுடையவை')))],
        selected: {_mine}, onSelectionChanged: (s) => setState(() => _mine = s.first)))),
      Expanded(child: Feed(
        desk: widget.desk, path: '/api/jobs/agenda?from=${iso(now)}&to=${iso(now.add(const Duration(days: 7)))}',
        empty: tr('No jobs here. An accepted quote becomes a job by itself.', 'Tiada kerja di sini. Sebut harga yang diterima menjadi kerja dengan sendirinya.', '这里没有工单。报价被接受后会自动变成工单。', 'இங்கே வேலைகள் இல்லை. ஏற்கப்பட்ட விலைப்புள்ளி தானாகவே வேலையாக மாறும்.'),
        build: (d, reload) => [
          for (final g in jobGroups(d, _mine ? '${widget.desk.me?['id']}' : null)) ...[
            Padding(padding: const EdgeInsets.fromLTRB(4, 4, 4, 10), child: Semantics(header: true, child: Text(g.title, style: Theme.of(context).textTheme.titleMedium?.copyWith(color: g.late ? Theme.of(context).colorScheme.error : null)))),
            for (final j in g.jobs) JobCard(desk: widget.desk, j: j, reload: reload),
          ],
        ],
      )),
    ]);
  }
}

typedef JobGroup = ({String title, bool late, List<Map<String, dynamic>> jobs});

/// Groups of the agenda that have something in them; `who` keeps one person's jobs.
List<JobGroup> jobGroups(Map<String, dynamic> d, String? who) {
  List<Map<String, dynamic>> pick(Object? l) => ((l ?? []) as List).cast<Map<String, dynamic>>().where((j) => who == null || (j['assignee'] as Map?)?['id'] == who).toList();
  final days = (d['days'] as List).cast<Map<String, dynamic>>();
  return <JobGroup>[
    (title: tr('Late', 'Lewat', '逾期', 'தாமதம்'), late: true, jobs: pick(d['overdue'])),
    for (final (i, x) in days.indexed) (title: i == 0 ? tr('Today', 'Hari ini', '今天', 'இன்று') : i == 1 ? tr('Tomorrow', 'Esok', '明天', 'நாளை') : day(DateTime.parse('${x['date']}')), late: false, jobs: pick(x['jobs'])),
    (title: tr('No date yet', 'Belum ada tarikh', '未定日期', 'தேதி இன்னும் இல்லை'), late: false, jobs: pick(d['unscheduled'])),
  ].where((g) => g.jobs.isNotEmpty).toList();
}

class JobCard extends StatefulWidget {
  const JobCard({super.key, required this.desk, required this.j, required this.reload});
  final Desk desk;
  final Map<String, dynamic> j;
  final Future<void> Function() reload;
  @override
  State<JobCard> createState() => _JobCardState();
}

class _JobCardState extends State<JobCard> {
  bool _busy = false;

  Future<void> _move(String to) async {
    setState(() => _busy = true);
    if (await act(context, () => widget.desk.call('/api/jobs/${widget.j['id']}', body: {'status': to}))) await widget.reload();
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    final (j, s) = (widget.j, '${widget.j['status']}');
    final what = '${j['summary'] ?? (j['customer'] == null ? '' : j['label'])}';
    return Card(child: Padding(padding: const EdgeInsets.fromLTRB(18, 14, 18, 12), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text('${j['customer'] ?? j['label']}', style: t.textTheme.titleSmall?.copyWith(fontSize: 16)),
      if (what.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 2), child: Text(what, maxLines: 3, overflow: TextOverflow.ellipsis)),
      if ('${j['notes'] ?? ''}'.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 4), child: Text('${j['notes']}', maxLines: 3, overflow: TextOverflow.ellipsis, style: TextStyle(color: t.colorScheme.onSurfaceVariant))),
      Padding(padding: const EdgeInsets.only(top: 6, bottom: 8), child: Text([
        if (j['label'] != what && j['customer'] != null) '${j['label']}', if (j['priority'] == 'high') tr('Urgent', 'Segera', '紧急', 'அவசரம்'),
        if (j['due_on'] != null) tr('due ${day(DateTime.parse('${j['due_on']}'))}', 'siap ${day(DateTime.parse('${j['due_on']}'))}', '${day(DateTime.parse('${j['due_on']}'))} 到期', '${day(DateTime.parse('${j['due_on']}'))} முடிக்க வேண்டும்'),
        '${(j['assignee'] as Map?)?['name'] ?? tr('nobody yet', 'belum ada orang', '尚未分配', 'இன்னும் யாரும் இல்லை')}',
      ].join(' · '), style: t.textTheme.bodySmall)),
      if (widget.desk.can('manage_contacts')) SegmentedButton<String>(
        showSelectedIcon: false,
        segments: [ButtonSegment(value: 'todo', label: Text(tr('To do', 'Belum', '待办', 'செய்ய'))), ButtonSegment(value: 'doing', label: Text(tr('Doing', 'Sedang', '进行中', 'நடப்பு'))), ButtonSegment(value: 'done', label: Text(tr('Done', 'Siap', '完成', 'முடிந்தது')))],
        selected: {s}, onSelectionChanged: _busy ? null : (v) => _move(v.first))
      else Text({'todo': tr('To do', 'Belum', '待办', 'செய்ய'), 'doing': tr('Doing', 'Sedang', '进行中', 'நடப்பு'), 'done': tr('Done', 'Siap', '完成', 'முடிந்தது')}[s] ?? s, style: const TextStyle(fontWeight: FontWeight.w600)),
    ])));
  }
}

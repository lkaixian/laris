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
        segments: [ButtonSegment(value: false, label: Text(tr('Everyone', 'Semua orang'))), ButtonSegment(value: true, label: Text(tr('Mine', 'Saya')))],
        selected: {_mine}, onSelectionChanged: (s) => setState(() => _mine = s.first)))),
      Expanded(child: Feed(
        desk: widget.desk, path: '/api/jobs/agenda?from=${iso(now)}&to=${iso(now.add(const Duration(days: 7)))}',
        empty: tr('No jobs here. An accepted quote becomes a job by itself.', 'Tiada kerja di sini. Sebut harga yang diterima menjadi kerja dengan sendirinya.'),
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
    (title: tr('Late', 'Lewat'), late: true, jobs: pick(d['overdue'])),
    for (final (i, x) in days.indexed) (title: i == 0 ? tr('Today', 'Hari ini') : i == 1 ? tr('Tomorrow', 'Esok') : day(DateTime.parse('${x['date']}')), late: false, jobs: pick(x['jobs'])),
    (title: tr('No date yet', 'Belum ada tarikh'), late: false, jobs: pick(d['unscheduled'])),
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
        if (j['label'] != what && j['customer'] != null) '${j['label']}', if (j['priority'] == 'high') tr('Urgent', 'Segera'),
        if (j['due_on'] != null) tr('due ${day(DateTime.parse('${j['due_on']}'))}', 'siap ${day(DateTime.parse('${j['due_on']}'))}'),
        '${(j['assignee'] as Map?)?['name'] ?? tr('nobody yet', 'belum ada orang')}',
      ].join(' · '), style: t.textTheme.bodySmall)),
      if (widget.desk.can('manage_contacts')) SegmentedButton<String>(
        showSelectedIcon: false,
        segments: [ButtonSegment(value: 'todo', label: Text(tr('To do', 'Belum'))), ButtonSegment(value: 'doing', label: Text(tr('Doing', 'Sedang'))), ButtonSegment(value: 'done', label: Text(tr('Done', 'Siap')))],
        selected: {s}, onSelectionChanged: _busy ? null : (v) => _move(v.first))
      else Text({'todo': tr('To do', 'Belum'), 'doing': tr('Doing', 'Sedang'), 'done': tr('Done', 'Siap')}[s] ?? s, style: const TextStyle(fontWeight: FontWeight.w600)),
    ])));
  }
}

import 'package:flutter/material.dart';

import '../api.dart';
import '../sfx.dart';
import '../ui.dart';
import '../widgets/live_cards.dart';
import 'resident/bills_tab.dart' show billKind;
import 'resident/maintenance_tab.dart' show maintIcons, maintStatus;

// ------------------------------------------------------------------ maintenance

/// Work orders: assign a technician, start, complete (with an optional fee that goes on the
/// unit's bill) or cancel. Residents are notified at every step.
class AdminMaintenance extends StatefulWidget {
  const AdminMaintenance({super.key});

  @override
  State<AdminMaintenance> createState() => _AdminMaintenanceState();
}

class _AdminMaintenanceState extends State<AdminMaintenance> {
  String _filter = 'active';
  List<Map> _technicians = [];
  int _version = 0;     // bumps to re-create the poller after an update, so the list refreshes at once

  @override
  void initState() {
    super.initState();
    api.get('/api/maintenance/meta').then((d) {
      if (mounted) setState(() => _technicians = List<Map>.from(d['technicians'] as List));
    }).catchError((_) {});
  }

  Future<void> _update(Map m, Map<String, dynamic> body) async {
    final res = await guard(context, () => api.patch('/api/admin/maintenance/${m['id']}', body));
    if (res != null && mounted) {
      sfx('success');
      toast(context, '${m['unit']} notified: ${(res['history'] as List).last['note']}');
      setState(() => _version++);
    }
  }

  Future<void> _assign(Map m) async {
    final skilled = _technicians.where((t) => (t['skills'] as List).contains(m['category'])).toList();
    final options = skilled.isEmpty ? _technicians : skilled;
    String? tech = options.firstOrNull?['id'] as String?;
    double visitIn = 2;
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => StatefulBuilder(
        builder: (context, set) => AlertDialog(
          title: Text('Assign · ${m['title']}'),
          content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
            RadioGroup<String>(
              groupValue: tech,
              onChanged: (v) => set(() => tech = v),
              child: Column(mainAxisSize: MainAxisSize.min, children: [
                for (final t in options)
                  RadioListTile<String>(
                    contentPadding: EdgeInsets.zero,
                    value: t['id'] as String,
                    title: Text(t['name'] as String),
                    subtitle: Text((t['skills'] as List).join(', ')),
                  ),
              ]),
            ),
            const SizedBox(height: 8),
            const Text('Visit', style: TextStyle(fontWeight: FontWeight.w600)),
            Wrap(spacing: 8, children: [
              for (final (v, l) in const [(1.0, 'In 1 h'), (2.0, 'In 2 h'), (20.0, 'Tomorrow')])
                ChoiceChip(label: Text(l), selected: visitIn == v, onSelected: (_) => set(() => visitIn = v)),
            ]),
          ]),
          actions: [
            TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
            FilledButton(onPressed: tech == null ? null : () => Navigator.pop(context, true), child: const Text('Assign')),
          ],
        ),
      ),
    );
    if (ok == true) await _update(m, {'status': 'assigned', 'technician': tech, 'visit_in_hours': visitIn});
  }

  Future<void> _complete(Map m) async {
    final fee = TextEditingController(text: m['where'] == 'common' ? '0' : '250');
    final note = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        title: const Text('Complete job'),
        content: Column(mainAxisSize: MainAxisSize.min, children: [
          TextField(
            controller: fee,
            keyboardType: TextInputType.number,
            decoration: InputDecoration(
              labelText: 'Fee (EGP)',
              helperText: m['where'] == 'common' ? 'Common area: usually free' : 'Billed to ${m['unit']}',
            ),
          ),
          const SizedBox(height: 10),
          TextField(controller: note, decoration: const InputDecoration(labelText: 'What was done (optional)')),
        ]),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Back')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Mark done')),
        ],
      ),
    );
    if (ok == true) {
      await _update(m, {'status': 'done', 'fee': int.tryParse(fee.text.trim()) ?? 0, 'note': note.text.trim()});
    }
  }

  @override
  Widget build(BuildContext context) => Poller(
        key: ValueKey(_version),
        path: '/api/maintenance',
        every: const Duration(seconds: 4),
        builder: (_, data) {
          if (data == null) return const Center(child: CircularProgressIndicator());
          final all = List<Map>.from(data as List);
          bool active(Map m) => !['done', 'cancelled'].contains(m['status']);
          final shown = all.where((m) => _filter == 'active' ? active(m) : !active(m)).toList();
          int count(String s) => all.where((m) => m['status'] == s).length;
          return ListView(padding: const EdgeInsets.all(20), children: [
            Wrap(spacing: 12, runSpacing: 12, children: [
              for (final (s, icon) in const [
                ('open', Icons.inbox_rounded),
                ('assigned', Icons.engineering_rounded),
                ('in_progress', Icons.construction_rounded),
                ('done', Icons.task_alt_rounded),
              ])
                SizedBox(
                  width: 170,
                  child: StatCard(icon: icon, label: maintStatus(s).$1, value: '${count(s)}', color: maintStatus(s).$2),
                ),
            ]),
            const SizedBox(height: 16),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'active', label: Text('Active')),
                ButtonSegment(value: 'closed', label: Text('Closed')),
              ],
              selected: {_filter},
              onSelectionChanged: (s) => setState(() => _filter = s.first),
            ),
            const SizedBox(height: 12),
            if (shown.isEmpty) const EmptyState(Icons.task_alt_rounded, 'Nothing here'),
            for (final m in shown) _WorkOrder(
              m,
              onAssign: () => _assign(m),
              onStart: () => _update(m, {'status': 'in_progress'}),
              onComplete: () => _complete(m),
              onCancel: () => _update(m, {'status': 'cancelled'}),
            ),
          ]);
        },
      );
}

class _WorkOrder extends StatelessWidget {
  const _WorkOrder(this.m, {required this.onAssign, required this.onStart, required this.onComplete, required this.onCancel});
  final Map m;
  final VoidCallback onAssign, onStart, onComplete, onCancel;

  @override
  Widget build(BuildContext context) {
    final status = m['status'] as String;
    final (label, color) = maintStatus(status);
    final urgent = m['urgency'] == 'urgent';
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Card(
        shape: urgent && status == 'open'
            ? RoundedRectangleBorder(borderRadius: BorderRadius.circular(16), side: const BorderSide(color: danger, width: 1.5))
            : null,
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              IconBadge(maintIcons[m['category']] ?? Icons.build_rounded, color: const Color(0xFFEA580C)),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('${m['unit']} · ${m['title']}', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
                  Text([
                    m['category_label'],
                    m['where'] == 'common' ? 'Common area' : 'Inside the unit',
                    'by ${m['created_by_name']}',
                    whenLabel(m['created_at']),
                    'prefers ${(m['preferred'] as String).toLowerCase()}',
                  ].join(' · '), style: const TextStyle(color: Color(0xFF667085), fontSize: 12)),
                  if ((m['description'] as String).isNotEmpty)
                    Padding(padding: const EdgeInsets.only(top: 4), child: Text(m['description'] as String)),
                  if (m['technician_name'] != null)
                    Text('Technician: ${m['technician_name']}${m['fee'] != null ? ' · fee ${egp(m['fee'] as num)}' : ''}'
                        '${m['rating'] != null ? ' · rated ${m['rating']}/5' : ''}',
                        style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13)),
                ]),
              ),
              Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
                StatusChip(label, color),
                if (urgent) const Padding(padding: EdgeInsets.only(top: 4), child: StatusChip('Urgent', danger)),
              ]),
            ]),
            if (status != 'done' && status != 'cancelled') ...[
              const SizedBox(height: 10),
              Wrap(spacing: 8, runSpacing: 8, alignment: WrapAlignment.end, children: [
                TextButton(onPressed: onCancel, child: const Text('Cancel')),
                if (status == 'open') FilledButton.tonal(onPressed: onAssign, child: const Text('Assign technician')),
                if (status == 'assigned') FilledButton.tonal(onPressed: onStart, child: const Text('Start work')),
                if (status == 'assigned' || status == 'in_progress') FilledButton(onPressed: onComplete, child: const Text('Complete')),
              ]),
            ],
          ]),
        ),
      ),
    );
  }
}

// ------------------------------------------------------------------ billing

/// Unit accounts: what's owed, what was billed this month and by what.
class AdminBilling extends StatelessWidget {
  const AdminBilling({super.key});

  @override
  Widget build(BuildContext context) => Poller(
        path: '/api/admin/billing',
        every: const Duration(seconds: 5),
        builder: (_, d) {
          if (d == null) return const Center(child: CircularProgressIndicator());
          final byKind = Map<String, dynamic>.from(d['by_kind'] as Map);
          final billed = (d['billed_month'] as num).toDouble();
          final units = List<Map>.from(d['units'] as List);
          final recent = List<Map>.from(d['recent'] as List);
          return ListView(padding: const EdgeInsets.all(20), children: [
            Wrap(spacing: 12, runSpacing: 12, children: [
              SizedBox(width: 220, child: StatCard(icon: Icons.account_balance_wallet_rounded, label: 'Outstanding',
                  value: egp(d['outstanding'] as num), caption: 'owed by units', color: amber)),
              SizedBox(width: 220, child: StatCard(icon: Icons.receipt_long_rounded, label: 'Billed this month',
                  value: egp(billed), caption: 'all services', color: brand)),
              SizedBox(width: 220, child: StatCard(icon: Icons.payments_rounded, label: 'Collected this month',
                  value: egp(d['collected_month'] as num), caption: 'payments received', color: success)),
            ]),
            const SectionTitle('Billed this month by service'),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(children: [
                  for (final e in (byKind.entries.toList()..sort((a, b) => (b.value as num).compareTo(a.value as num))))
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 5),
                      child: Row(children: [
                        Icon(billKind(e.key).$2, size: 18, color: billKind(e.key).$3),
                        const SizedBox(width: 10),
                        SizedBox(width: 140, child: Text(billKind(e.key).$1, style: const TextStyle(fontWeight: FontWeight.w600))),
                        Expanded(
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(4),
                            child: LinearProgressIndicator(
                              value: billed <= 0 ? 0 : ((e.value as num) / billed).clamp(0.0, 1.0).toDouble(),
                              minHeight: 10,
                              color: billKind(e.key).$3,
                              backgroundColor: const Color(0xFFF2F4F7),
                            ),
                          ),
                        ),
                        SizedBox(width: 100, child: Text(egp(e.value as num), textAlign: TextAlign.right,
                            style: const TextStyle(fontWeight: FontWeight.w700))),
                      ]),
                    ),
                ]),
              ),
            ),
            const SectionTitle('Unit accounts'),
            Card(
              clipBehavior: Clip.antiAlias,
              child: SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: DataTable(
                  headingTextStyle: const TextStyle(fontWeight: FontWeight.w700, color: Color(0xFF344054)),
                  columns: const [
                    DataColumn(label: Text('Unit')),
                    DataColumn(label: Text('Owner')),
                    DataColumn(label: Text('This month'), numeric: true),
                    DataColumn(label: Text('Balance'), numeric: true),
                  ],
                  rows: [
                    for (final u in units)
                      DataRow(cells: [
                        DataCell(Text(u['unit'] as String, style: const TextStyle(fontWeight: FontWeight.w600))),
                        DataCell(Text(u['owner'] as String)),
                        DataCell(Text(egp(u['month'] as num))),
                        DataCell(Text(egp(u['balance'] as num),
                            style: TextStyle(fontWeight: FontWeight.w700, color: (u['balance'] as num) > 0 ? danger : success))),
                      ]),
                  ],
                ),
              ),
            ),
            const SectionTitle('Latest charges'),
            Card(
              clipBehavior: Clip.antiAlias,
              child: Column(children: [
                for (final c in recent)
                  ListTile(
                    dense: true,
                    leading: Icon(billKind(c['kind'] as String).$2, color: billKind(c['kind'] as String).$3),
                    title: Text('${c['unit']} · ${c['description']}'),
                    subtitle: Text(whenLabel(c['ts'])),
                    trailing: Text(egp(c['amount'] as num), style: const TextStyle(fontWeight: FontWeight.w700)),
                  ),
              ]),
            ),
          ]);
        },
      );
}

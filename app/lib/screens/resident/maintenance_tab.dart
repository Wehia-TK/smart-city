import 'package:flutter/material.dart';

import '../../api.dart';
import '../../sfx.dart';
import '../../ui.dart';

/// Maintenance requests: report a problem, follow it from "received" to "done", rate the job.
class MaintenanceTab extends StatefulWidget {
  const MaintenanceTab({super.key});

  @override
  State<MaintenanceTab> createState() => MaintenanceTabState();
}

const maintIcons = {
  'plumbing': Icons.plumbing_rounded,
  'electrical': Icons.electrical_services_rounded,
  'ac': Icons.ac_unit_rounded,
  'carpentry': Icons.handyman_rounded,
  'painting': Icons.format_paint_rounded,
  'appliance': Icons.kitchen_rounded,
  'pest': Icons.pest_control_rounded,
  'other': Icons.build_rounded,
};

const maintSteps = [('open', 'Received'), ('assigned', 'Assigned'), ('in_progress', 'In progress'), ('done', 'Done')];

(String, Color) maintStatus(String s) => switch (s) {
      'open' => ('Received', amber),
      'assigned' => ('Assigned', const Color(0xFF2563EB)),
      'in_progress' => ('In progress', const Color(0xFF7C3AED)),
      'done' => ('Done', success),
      _ => ('Cancelled', const Color(0xFF98A2B3)),
    };

class MaintenanceTabState extends State<MaintenanceTab> {
  List<Map>? _items;

  @override
  void initState() {
    super.initState();
    load();
  }

  Future<void> load() async {
    try {
      final list = List<Map>.from(await api.get('/api/maintenance') as List);
      if (mounted) setState(() => _items = list);
    } catch (_) {}
  }

  Future<void> _report() async {
    final created = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => const _ReportSheet(),
    );
    if (created == true) load();
  }

  Future<void> _cancel(Map m) async {
    if (await guard(context, () => api.post('/api/maintenance/${m['id']}/cancel')) != null) load();
  }

  Future<void> _rate(Map m, int stars) async {
    if (await guard(context, () => api.post('/api/maintenance/${m['id']}/rate', {'stars': stars})) != null) {
      sfx('success');
      load();
    }
  }

  @override
  Widget build(BuildContext context) {
    final items = _items;
    final open = items?.where((m) => !['done', 'cancelled'].contains(m['status'])).toList() ?? [];
    final closed = items?.where((m) => ['done', 'cancelled'].contains(m['status'])).toList() ?? [];
    return RefreshIndicator(
      onRefresh: load,
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 4, 16, 24), children: [
        FilledButton.icon(onPressed: _report, icon: const Icon(Icons.build_rounded), label: const Text('Report a problem')),
        const Padding(
          padding: EdgeInsets.fromLTRB(4, 8, 4, 0),
          child: Text('Common-area repairs are free. Work inside your unit is billed to your account when it\'s done.',
              style: TextStyle(fontSize: 12, color: Color(0xFF667085))),
        ),
        SectionTitle('Open requests (${open.length})'),
        if (items == null)
          const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator()))
        else if (open.isEmpty)
          const EmptyState(Icons.check_circle_outline_rounded, 'Nothing open. Everything works!')
        else
          for (final m in open) _RequestCard(m, onCancel: () => _cancel(m)),
        if (closed.isNotEmpty) ...[
          const SectionTitle('History'),
          for (final m in closed) _RequestCard(m, onRate: (s) => _rate(m, s)),
        ],
      ]),
    );
  }
}

class _RequestCard extends StatelessWidget {
  const _RequestCard(this.m, {this.onCancel, this.onRate});
  final Map m;
  final VoidCallback? onCancel;
  final void Function(int stars)? onRate;

  @override
  Widget build(BuildContext context) {
    final status = m['status'] as String;
    final (label, color) = maintStatus(status);
    final history = List<Map>.from(m['history'] as List);
    final stepIndex = maintSteps.indexWhere((s) => s.$1 == status);
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              IconBadge(maintIcons[m['category']] ?? Icons.build_rounded, color: const Color(0xFFEA580C)),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(m['title'] as String, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
                  Text([
                    m['category_label'],
                    m['where'] == 'common' ? 'Common area' : 'In my unit',
                    if (m['urgency'] == 'urgent') 'Urgent',
                    whenLabel(m['created_at']),
                  ].join(' · '), style: const TextStyle(color: Color(0xFF667085), fontSize: 12)),
                ]),
              ),
              StatusChip(label, color),
            ]),
            if (stepIndex >= 0) ...[
              const SizedBox(height: 12),
              Row(children: [
                for (final (i, (_, l)) in maintSteps.indexed) ...[
                  if (i > 0) Expanded(child: Container(height: 2, color: i <= stepIndex ? color : const Color(0xFFE4E7EC))),
                  Column(children: [
                    Icon(i <= stepIndex ? Icons.check_circle_rounded : Icons.radio_button_unchecked_rounded,
                        size: 18, color: i <= stepIndex ? color : const Color(0xFFD0D5DD)),
                    Text(l, style: TextStyle(fontSize: 10, color: i <= stepIndex ? const Color(0xFF344054) : const Color(0xFF98A2B3))),
                  ]),
                ],
              ]),
            ],
            const SizedBox(height: 10),
            Container(
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(color: const Color(0xFFF9FAFB), borderRadius: BorderRadius.circular(10)),
              child: Row(children: [
                const Icon(Icons.info_outline_rounded, size: 16, color: Color(0xFF667085)),
                const SizedBox(width: 8),
                Expanded(
                  child: Text('${history.last['note']} · ${whenLabel(history.last['ts'])}',
                      style: const TextStyle(fontSize: 13, color: Color(0xFF344054))),
                ),
              ]),
            ),
            if (m['technician_name'] != null && status != 'done')
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Text('Technician: ${m['technician_name']}${m['visit_at'] != null ? ' · visit ${whenLabel(m['visit_at'])}' : ''}',
                    style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
              ),
            if (status == 'done') ...[
              const SizedBox(height: 8),
              Row(children: [
                Text(m['fee'] == null || m['fee'] == 0 ? 'No charge' : '${egp(m['fee'] as num)} billed',
                    style: const TextStyle(fontWeight: FontWeight.w600)),
                const Spacer(),
                for (var s = 1; s <= 5; s++)
                  InkWell(
                    onTap: m['rating'] == null && onRate != null ? () => onRate!(s) : null,
                    child: Icon(s <= ((m['rating'] as num?) ?? 0) ? Icons.star_rounded : Icons.star_outline_rounded,
                        color: amber, size: 26),
                  ),
              ]),
              if (m['rating'] == null)
                const Align(
                  alignment: Alignment.centerRight,
                  child: Text('Rate the job', style: TextStyle(fontSize: 11, color: Color(0xFF667085))),
                ),
            ],
            if (onCancel != null && (status == 'open' || status == 'assigned'))
              Align(
                alignment: Alignment.centerRight,
                child: TextButton(onPressed: onCancel, child: const Text('Cancel request')),
              ),
          ]),
        ),
      ),
    );
  }
}

class _ReportSheet extends StatefulWidget {
  const _ReportSheet();

  @override
  State<_ReportSheet> createState() => _ReportSheetState();
}

class _ReportSheetState extends State<_ReportSheet> {
  Map<String, dynamic> _categories = {};
  String? _category;
  final _title = TextEditingController();
  final _details = TextEditingController();
  String _where = 'unit';
  bool _urgent = false;
  String _preferred = 'Any time';
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    api.get('/api/maintenance/meta').then((d) {
      if (mounted) setState(() => _categories = Map<String, dynamic>.from(d['categories'] as Map));
    }).catchError((_) {});
  }

  Future<void> _submit() async {
    setState(() => _busy = true);
    final res = await guard(context, () => api.post('/api/maintenance', {
          'category': _category,
          'title': _title.text.trim(),
          'description': _details.text.trim(),
          'where': _where,
          'urgency': _urgent ? 'urgent' : 'normal',
          'preferred': _preferred,
        }));
    if (!mounted) return;
    setState(() => _busy = false);
    if (res != null) {
      sfx('success');
      toast(context, 'Request sent. We\'ll notify you when a technician is assigned.');
      Navigator.pop(context, true);
    }
  }

  @override
  Widget build(BuildContext context) => SingleChildScrollView(
        padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(context).viewInsets.bottom + 20),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const Text('Report a problem', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
          const SizedBox(height: 14),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final e in _categories.entries)
              ChoiceChip(
                avatar: Icon(maintIcons[e.key] ?? Icons.build_rounded, size: 18),
                label: Text(e.value as String),
                selected: _category == e.key,
                onSelected: (_) => setState(() => _category = e.key),
              ),
          ]),
          const SizedBox(height: 14),
          TextField(controller: _title, decoration: const InputDecoration(labelText: 'What\'s wrong?', hintText: 'e.g. Bathroom tap is dripping')),
          const SizedBox(height: 10),
          TextField(controller: _details, maxLines: 3, decoration: const InputDecoration(labelText: 'Details (optional)')),
          const SizedBox(height: 14),
          SegmentedButton<String>(
            segments: const [
              ButtonSegment(value: 'unit', icon: Icon(Icons.home_rounded), label: Text('In my unit')),
              ButtonSegment(value: 'common', icon: Icon(Icons.apartment_rounded), label: Text('Common area')),
            ],
            selected: {_where},
            onSelectionChanged: (s) => setState(() => _where = s.first),
          ),
          const SizedBox(height: 12),
          const Text('Best time for a visit', style: TextStyle(fontWeight: FontWeight.w600)),
          const SizedBox(height: 6),
          Wrap(spacing: 8, children: [
            for (final p in const ['Any time', 'Morning', 'Afternoon', 'Evening'])
              ChoiceChip(label: Text(p), selected: _preferred == p, onSelected: (_) => setState(() => _preferred = p)),
          ]),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            value: _urgent,
            onChanged: (v) => setState(() => _urgent = v),
            title: const Text('Urgent'),
            subtitle: const Text('Water leaking, no power, a safety risk'),
          ),
          const SizedBox(height: 8),
          FilledButton(
            onPressed: _busy || _category == null ? null : _submit,
            child: Text(_category == null ? 'Choose a category' : 'Send request'),
          ),
        ]),
      );
}

import 'package:flutter/material.dart';

import '../api.dart';
import '../sfx.dart';
import '../ui.dart';
import '../widgets/bar_chart.dart';
import '../widgets/community.dart';
import '../widgets/live_cards.dart';

const _buildings = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T', 'U', 'V'];

// ------------------------------------------------------------------ safety

/// Raise and track building emergencies (gas, fire, water). In production the
/// environment nodes raise gas alerts automatically; here management triggers them.
class AdminSafety extends StatefulWidget {
  const AdminSafety({super.key});

  @override
  State<AdminSafety> createState() => _AdminSafetyState();
}

class _AdminSafetyState extends State<AdminSafety> {
  String _building = 'C';
  String _kind = 'gas';
  bool _busy = false;

  Future<void> _raise() async {
    final where = _building == 'V' ? 'all villas' : 'Building $_building';
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        icon: const Icon(Icons.warning_amber_rounded, color: danger, size: 40),
        title: Text('Raise alert for $where?'),
        content: const Text('Every resident there gets a full-screen alarm with a siren until they confirm they\'re safe.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(
              style: FilledButton.styleFrom(backgroundColor: danger),
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Raise alert')),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    setState(() => _busy = true);
    final res = await guard(context, () => api.post('/api/admin/alerts', {
          'kind': _kind,
          'building': _building,
          'source': _kind == 'gas' ? 'MQ-135 gas sensor (simulated) · env node' : 'Manual trigger (admin)',
        }));
    if (!mounted) return;
    setState(() => _busy = false);
    if (res != null) {
      sfx('siren');
      toast(context, 'Alert raised. Residents are being alarmed.');
    }
  }

  Future<void> _resolve(Map a) async {
    if (await guard(context, () => api.post('/api/admin/alerts/${a['id']}/resolve')) != null && mounted) {
      sfx('success');
      toast(context, '${a['label']} in Building ${a['building']} resolved');
    }
  }

  @override
  Widget build(BuildContext context) => ListView(padding: const EdgeInsets.all(20), children: [
        PhoneWidth(
          maxWidth: 760,
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  const Row(children: [
                    IconBadge(Icons.sensors_rounded, color: danger),
                    SizedBox(width: 12),
                    Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text('Raise a building alert', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
                        Text('Gas alerts come from the environment nodes automatically once installed.',
                            style: TextStyle(color: Color(0xFF667085), fontSize: 13)),
                      ]),
                    ),
                  ]),
                  const SizedBox(height: 14),
                  SegmentedButton<String>(
                    segments: const [
                      ButtonSegment(value: 'gas', icon: Icon(Icons.local_fire_department_outlined), label: Text('Gas leak')),
                      ButtonSegment(value: 'fire', icon: Icon(Icons.fireplace_outlined), label: Text('Fire')),
                      ButtonSegment(value: 'water', icon: Icon(Icons.water_drop_outlined), label: Text('Water leak')),
                    ],
                    selected: {_kind},
                    onSelectionChanged: (s) => setState(() => _kind = s.first),
                  ),
                  const SizedBox(height: 12),
                  Wrap(spacing: 6, runSpacing: 6, children: [
                    for (final b in _buildings)
                      ChoiceChip(label: Text(b == 'V' ? 'Villas' : b), selected: _building == b, onSelected: (_) => setState(() => _building = b)),
                  ]),
                  const SizedBox(height: 14),
                  FilledButton.icon(
                    style: FilledButton.styleFrom(backgroundColor: danger),
                    onPressed: _busy ? null : _raise,
                    icon: const Icon(Icons.campaign_rounded),
                    label: Text('Raise alert · ${_building == 'V' ? 'Villas' : 'Building $_building'}'),
                  ),
                ]),
              ),
            ),
            const SectionTitle('Alerts'),
            Poller(
              path: '/api/admin/alerts',
              every: const Duration(seconds: 2),
              builder: (_, data) {
                final alerts = data is List ? List<Map>.from(data) : <Map>[];
                if (alerts.isEmpty) return const EmptyState(Icons.verified_user_outlined, 'No alerts. All buildings are safe.');
                return Column(children: [for (final a in alerts) _AlertCard(a, onResolve: () => _resolve(a))]);
              },
            ),
          ]),
        ),
      ]);
}

class _AlertCard extends StatelessWidget {
  const _AlertCard(this.a, {required this.onResolve});
  final Map a;
  final VoidCallback onResolve;

  @override
  Widget build(BuildContext context) {
    final active = a['active'] == true;
    final affected = (a['affected'] as num).toInt();
    final safe = (a['safe_count'] as num).toInt();
    final residents = List<Map>.from(a['residents'] as List? ?? []);
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Card(
        color: active ? const Color(0xFFFEF2F2) : null,
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              IconBadge(Icons.warning_amber_rounded, color: active ? danger : const Color(0xFF98A2B3)),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('${a['label']} · ${a['building'] == 'V' ? 'Villas' : 'Building ${a['building']}'}',
                      style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16)),
                  Text('${a['source']} · ${whenLabel((a['created_at'] as num).round())}${active ? '' : ' · resolved'}',
                      style: const TextStyle(fontSize: 12, color: Color(0xFF667085))),
                ]),
              ),
              if (active) FilledButton.tonal(onPressed: onResolve, child: const Text('Resolve')),
            ]),
            const SizedBox(height: 10),
            Row(children: [
              Expanded(
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(6),
                  child: LinearProgressIndicator(
                    value: affected == 0 ? 1 : safe / affected,
                    minHeight: 8,
                    color: success,
                    backgroundColor: const Color(0xFFFECACA),
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Text('$safe / $affected safe', style: const TextStyle(fontWeight: FontWeight.w700)),
            ]),
            if (residents.isNotEmpty) ...[
              const SizedBox(height: 10),
              Wrap(spacing: 6, runSpacing: 6, children: [
                for (final r in residents)
                  Chip(
                    visualDensity: VisualDensity.compact,
                    avatar: Icon(r['safe'] == true ? Icons.check_circle_rounded : Icons.help_outline_rounded,
                        size: 18, color: r['safe'] == true ? success : danger),
                    label: Text('${r['name']} · ${r['unit']}', style: const TextStyle(fontSize: 12)),
                  ),
              ]),
            ],
          ]),
        ),
      ),
    );
  }
}

// ------------------------------------------------------------------ notices

class AdminNotices extends StatefulWidget {
  const AdminNotices({super.key});

  @override
  State<AdminNotices> createState() => _AdminNoticesState();
}

class _AdminNoticesState extends State<AdminNotices> {
  final _title = TextEditingController();
  final _body = TextEditingController();
  bool _important = false;
  bool _busy = false;
  int _reload = 0;

  Future<void> _post() async {
    setState(() => _busy = true);
    final res = await guard(context, () => api.post('/api/admin/announcements',
        {'title': _title.text.trim(), 'body': _body.text.trim(), 'priority': _important ? 'important' : 'info'}));
    if (!mounted) return;
    setState(() { _busy = false; if (res != null) _reload++; });
    if (res != null) {
      _title.clear();
      _body.clear();
      sfx('chime');
      toast(context, 'Posted. Residents are notified now.');
    }
  }

  Future<void> _delete(Map a) async {
    if (await guard(context, () => api.delete('/api/admin/announcements/${a['id']}')) != null && mounted) setState(() => _reload++);
  }

  @override
  Widget build(BuildContext context) => ListView(padding: const EdgeInsets.all(20), children: [
        PhoneWidth(
          maxWidth: 760,
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  const Text('New announcement', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
                  const SizedBox(height: 12),
                  TextField(controller: _title, decoration: const InputDecoration(labelText: 'Title')),
                  const SizedBox(height: 10),
                  TextField(controller: _body, minLines: 2, maxLines: 4, decoration: const InputDecoration(labelText: 'Details (optional)')),
                  const SizedBox(height: 6),
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    title: const Text('Mark as important'),
                    value: _important,
                    onChanged: (v) => setState(() => _important = v),
                  ),
                  FilledButton.icon(onPressed: _busy ? null : _post, icon: const Icon(Icons.send_rounded), label: const Text('Post to all residents')),
                ]),
              ),
            ),
            const SectionTitle('Posted'),
            Poller(
              key: ValueKey(_reload),
              path: '/api/announcements',
              every: const Duration(seconds: 10),
              builder: (_, data) {
                final items = data is List ? List<Map>.from(data) : <Map>[];
                if (items.isEmpty) return const EmptyState(Icons.campaign_outlined, 'Nothing posted yet');
                return Column(children: [for (final a in items) AnnouncementCard(a, onDelete: () => _delete(a))]);
              },
            ),
          ]),
        ),
      ]);
}

// ------------------------------------------------------------------ analytics

class AdminAnalytics extends StatelessWidget {
  const AdminAnalytics({super.key});

  static const _courtColors = [Color(0xFF1D4ED8), Color(0xFF60A5FA), success];

  @override
  Widget build(BuildContext context) => Poller(
        path: '/api/admin/analytics',
        every: const Duration(seconds: 5),
        builder: (_, d) {
          if (d is! Map) return const Center(child: CircularProgressIndicator());
          final entries = List<Map>.from(d['entries_by_hour'] as List);
          final days = List<Map>.from(d['bookings_next_7'] as List);
          final facilities = List<Map>.from(d['facilities'] as List);
          final plans = List<Map>.from(d['memberships_by_plan'] as List);
          final todayTotal = entries.fold<num>(0, (s, e) => s + (e['typical'] as num) + (e['today'] as num));
          final bookingsTotal = days.fold<num>(0, (s, day) => s + facilities.fold<num>(0, (t, f) => t + (day[f['id']] as num)));
          final members = plans.fold<num>(0, (s, p) => s + (p['count'] as num));
          final revenue = plans.fold<num>(0, (s, p) => s + (p['revenue'] as num));
          return ListView(padding: const EdgeInsets.all(20), children: [
            Wrap(spacing: 12, runSpacing: 12, children: [
              SizedBox(width: 220, child: StatCard(icon: Icons.login_rounded, label: 'Gate entries today', value: '$todayTotal', caption: 'so far, all gates', color: brand)),
              SizedBox(width: 220, child: StatCard(icon: Icons.sports_tennis_rounded, label: 'Court bookings', value: '$bookingsTotal', caption: 'next 7 days', color: const Color(0xFF1D4ED8))),
              SizedBox(width: 220, child: StatCard(icon: Icons.card_membership_rounded, label: 'Active memberships', value: '$members', caption: '${egp(revenue)} in plans', color: success)),
              SizedBox(width: 220, child: StatCard(icon: Icons.apartment_rounded, label: 'Occupancy', value: '${d['occupied_units']} / ${d['units']}', caption: 'units with residents', color: const Color(0xFF6366F1))),
            ]),
            _ChartCard(
              title: 'Gate entries by hour · today',
              child: BarChart(
                height: 170,
                labelEvery: 3,
                colors: const [Color(0xFF99F6E4), brand],
                legend: const ['Typical traffic', 'Scanned in the app today'],
                bars: [
                  for (final e in entries)
                    Bar(two(e['hour'] as int), [(e['typical'] as num).toDouble(), (e['today'] as num).toDouble()],
                        highlight: e == entries.last),
                ],
              ),
            ),
            _ChartCard(
              title: 'Court bookings · next 7 days',
              child: BarChart(
                height: 150,
                colors: _courtColors,
                legend: [for (final f in facilities) f['name'] as String],
                bars: [
                  for (final day in days)
                    Bar(dayLabel(DateTime.parse(day['date'] as String)).split(' ').first,
                        [for (final f in facilities) (day[f['id']] as num).toDouble()],
                        caption: '${facilities.fold<num>(0, (t, f) => t + (day[f['id']] as num))}'),
                ],
              ),
            ),
            _ChartCard(
              title: 'Active memberships by plan',
              child: BarChart(
                height: 130,
                colors: const [success],
                bars: [
                  for (final p in plans)
                    Bar((p['name'] as String).replaceAll(' · Annual', ' (yr)'), [(p['count'] as num).toDouble()],
                        caption: '${p['count']} · ${egp(p['revenue'] as num)}'),
                ],
              ),
            ),
          ]);
        },
      );
}

class _ChartCard extends StatelessWidget {
  const _ChartCard({required this.title, required this.child});
  final String title;
  final Widget child;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: 16),
        child: Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(title, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
              const SizedBox(height: 14),
              child,
            ]),
          ),
        ),
      );
}

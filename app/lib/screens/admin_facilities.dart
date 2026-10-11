import 'package:flutter/material.dart';

import '../ui.dart';
import '../widgets/live_cards.dart';

/// Management view of courts and memberships: daily schedule, utilisation and revenue.
class AdminFacilities extends StatefulWidget {
  const AdminFacilities({super.key});

  @override
  State<AdminFacilities> createState() => _AdminFacilitiesState();
}

class _AdminFacilitiesState extends State<AdminFacilities> {
  final _days = List.generate(8, (i) => DateTime.now().add(Duration(days: i)));
  int _day = 0;

  @override
  Widget build(BuildContext context) {
    return Poller(
      key: ValueKey(_day),
      path: '/api/admin/facilities?date=${isoDate(_days[_day])}',
      every: const Duration(seconds: 5),
      builder: (_, d) {
        if (d == null) return const Center(child: CircularProgressIndicator());
        final schedule = List<Map>.from(d['schedule'] as List);
        final members = List<Map>.from(d['memberships'] as List);
        return ListView(padding: const EdgeInsets.all(20), children: [
          Wrap(spacing: 12, runSpacing: 12, children: [
            for (final (icon, label, value, caption, color) in [
              (Icons.card_membership_rounded, 'Active memberships', '${d['active_memberships']}', '${d['family_memberships']} family plans', brand),
              (Icons.payments_rounded, 'Membership revenue', egp(d['membership_revenue_30d'] as num), 'last 30 days', success),
              (Icons.sports_tennis_rounded, 'Court revenue', egp(d['court_revenue_today'] as num), dayLabel(_days[_day]), const Color(0xFF1D4ED8)),
            ])
              SizedBox(width: 230, child: StatCard(icon: icon, label: label, value: value, caption: caption, color: color)),
          ]),
          SectionTitle('Court schedule · ${dayLabel(_days[_day])}'),
          SizedBox(
            height: 40,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              itemCount: _days.length,
              separatorBuilder: (_, _) => const SizedBox(width: 8),
              itemBuilder: (_, i) => ChoiceChip(label: Text(dayLabel(_days[i])), selected: _day == i, onSelected: (_) => setState(() => _day = i)),
            ),
          ),
          const SizedBox(height: 12),
          for (final s in schedule) _CourtRow(s),
          const SectionTitle('Members'),
          Card(
            clipBehavior: Clip.antiAlias,
            child: members.isEmpty
                ? const EmptyState(Icons.card_membership_rounded, 'No active memberships')
                : Column(children: [
                    for (final m in members)
                      ListTile(
                        leading: IconBadge((m['plan_info'] as Map)['scope'] == 'family' ? Icons.family_restroom_rounded : Icons.person_rounded),
                        title: Text('${m['unit']} · ${(m['plan_info'] as Map)['name']}', style: const TextStyle(fontWeight: FontWeight.w600)),
                        subtitle: Text('${(m['covered'] as List).map((u) => (u as Map)['name']).join(', ')} · until ${dayLabel(fromEpoch(m['end']))}'),
                        trailing: Text(egp(m['price'] as num), style: const TextStyle(fontWeight: FontWeight.w700)),
                      ),
                  ]),
          ),
        ]);
      },
    );
  }
}

class _CourtRow extends StatelessWidget {
  const _CourtRow(this.s);
  final Map s;

  Widget _slot(int h, Map? b) => Tooltip(
        message: b == null ? '${two(h)}:00 free' : '${two(h)}:00 · ${b['unit']} · ${b['user_name']}',
        child: Container(
          width: 50,
          padding: const EdgeInsets.symmetric(vertical: 6),
          decoration: BoxDecoration(color: b == null ? const Color(0xFFF2F4F7) : brand, borderRadius: BorderRadius.circular(6)),
          child: Column(children: [
            Text('${two(h)}:00',
                style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: b == null ? const Color(0xFF667085) : Colors.white)),
            Text(b == null ? '—' : b['unit'] as String,
                style: TextStyle(fontSize: 10, color: b == null ? const Color(0xFF98A2B3) : Colors.white70)),
          ]),
        ),
      );

  @override
  Widget build(BuildContext context) {
    final f = s['facility'] as Map;
    final byHour = {for (final b in s['bookings'] as List) (b as Map)['hour']: b};
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              IconBadge(f['type'] == 'padel' ? Icons.sports_tennis_rounded : Icons.sports_soccer_rounded,
                  color: f['type'] == 'padel' ? const Color(0xFF1D4ED8) : success),
              const SizedBox(width: 10),
              Expanded(child: Text(f['name'] as String, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16))),
              Text('${s['utilisation']}% booked', style: const TextStyle(fontWeight: FontWeight.w700, color: brand)),
            ]),
            const SizedBox(height: 10),
            Wrap(spacing: 4, runSpacing: 4, children: [
              for (var h = f['open'] as int; h < (f['close'] as int); h++) _slot(h, byHour[h]),
            ]),
          ]),
        ),
      ),
    );
  }
}

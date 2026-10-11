import 'package:flutter/material.dart';

import '../../api.dart';
import '../../sfx.dart';
import '../../ui.dart';

/// The unit's compound account: everything paid for in the app (courts, memberships,
/// parking, maintenance) plus the monthly service charge, settled once a month.
class BillsTab extends StatefulWidget {
  const BillsTab({super.key});

  @override
  State<BillsTab> createState() => BillsTabState();
}

const billKinds = {
  'service': ('Service charge', Icons.apartment_rounded, Color(0xFF0F766E)),
  'court': ('Courts', Icons.sports_tennis_rounded, Color(0xFF16A34A)),
  'membership': ('Club membership', Icons.fitness_center_rounded, Color(0xFF7C3AED)),
  'parking': ('Parking', Icons.local_parking_rounded, Color(0xFF2563EB)),
  'maintenance': ('Maintenance', Icons.build_rounded, Color(0xFFEA580C)),
  'payment': ('Payment', Icons.check_circle_rounded, Color(0xFF16A34A)),
};

(String, IconData, Color) billKind(String? k) => billKinds[k] ?? ('Other', Icons.receipt_long_rounded, const Color(0xFF667085));

class BillsTabState extends State<BillsTab> {
  Map? _bill;

  @override
  void initState() {
    super.initState();
    load();
  }

  Future<void> load() async {
    try {
      final b = await api.get('/api/billing') as Map;
      if (mounted) setState(() => _bill = b);
    } catch (_) {}
  }

  Future<void> _pay() async {
    final amount = _bill!['balance'] as num;
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        icon: const IconBadge(Icons.credit_card_rounded, size: 52),
        title: Text('Pay ${egp(amount)}?'),
        content: const Text('In the real system this opens the payment provider (card, Fawry or InstaPay).\n\n'
            'Demo: no payment is taken and no card details are needed.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Back')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Pay now (demo)')),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    if (await guard(context, () => api.post('/api/billing/pay')) != null && mounted) {
      sfx('success');
      toast(context, 'Payment recorded. Thank you!');
      load();
    }
  }

  @override
  Widget build(BuildContext context) {
    final b = _bill;
    if (b == null) return const Center(child: CircularProgressIndicator());
    final balance = b['balance'] as num;
    final byKind = Map<String, dynamic>.from(b['by_kind'] as Map);
    final items = List<Map>.from(b['items'] as List);
    final due = DateTime.parse(b['due_date'] as String);
    return RefreshIndicator(
      onRefresh: load,
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 4, 16, 24), children: [
        Card(
          color: const Color(0xFF0F172A),
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('Balance · unit ${b['unit']}', style: const TextStyle(color: Colors.white70)),
              const SizedBox(height: 4),
              Text(egp(balance), style: const TextStyle(color: Colors.white, fontSize: 34, fontWeight: FontWeight.w900)),
              Text(balance > 0 ? 'Due by ${dayLabel(due)}' : 'All paid up',
                  style: TextStyle(color: balance > 0 ? const Color(0xFFFCD34D) : const Color(0xFF86EFAC))),
              const SizedBox(height: 14),
              if (api.isOwner)
                FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: const Color(0xFF5EEAD4), foregroundColor: const Color(0xFF0F172A)),
                  onPressed: balance > 0 ? _pay : null,
                  icon: const Icon(Icons.credit_card_rounded),
                  label: Text(balance > 0 ? 'Pay ${egp(balance)}' : 'Nothing to pay'),
                )
              else
                const Text('The unit owner settles the bill.', style: TextStyle(color: Colors.white60, fontSize: 12)),
            ]),
          ),
        ),
        SectionTitle('This month', trailing: Text(egp(b['month_total'] as num), style: const TextStyle(fontWeight: FontWeight.w700))),
        if (byKind.isEmpty)
          const EmptyState(Icons.receipt_long_rounded, 'Nothing billed this month')
        else
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(children: [
                for (final e in (byKind.entries.toList()..sort((a, b) => (b.value as num).compareTo(a.value as num))))
                  _KindRow(kind: e.key, amount: e.value as num, total: (b['month_total'] as num).toDouble()),
              ]),
            ),
          ),
        const SectionTitle('Statement'),
        Card(
          clipBehavior: Clip.antiAlias,
          child: Column(children: [
            for (final (i, item) in items.indexed) ...[
              if (i > 0) const Divider(height: 1),
              _StatementRow(item),
            ],
          ]),
        ),
      ]),
    );
  }
}

class _KindRow extends StatelessWidget {
  const _KindRow({required this.kind, required this.amount, required this.total});
  final String kind;
  final num amount;
  final double total;

  @override
  Widget build(BuildContext context) {
    final (label, icon, color) = billKind(kind);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 5),
      child: Row(children: [
        Icon(icon, size: 18, color: color),
        const SizedBox(width: 10),
        SizedBox(width: 120, child: Text(label, style: const TextStyle(fontWeight: FontWeight.w600))),
        Expanded(
          child: ClipRRect(
            borderRadius: BorderRadius.circular(4),
            child: LinearProgressIndicator(
              value: total <= 0 ? 0 : (amount / total).clamp(0.0, 1.0).toDouble(),
              minHeight: 8,
              color: color,
              backgroundColor: const Color(0xFFF2F4F7),
            ),
          ),
        ),
        const SizedBox(width: 10),
        SizedBox(width: 84, child: Text(egp(amount), textAlign: TextAlign.right, style: const TextStyle(fontWeight: FontWeight.w700))),
      ]),
    );
  }
}

class _StatementRow extends StatelessWidget {
  const _StatementRow(this.item);
  final Map item;

  @override
  Widget build(BuildContext context) {
    final payment = item['type'] == 'payment';
    final amount = item['amount'] as num;
    final (_, icon, color) = billKind(item['kind'] as String?);
    final credit = payment || amount < 0;
    return ListTile(
      dense: true,
      leading: IconBadge(icon, color: color, size: 34),
      title: Text(item['description'] as String, style: const TextStyle(fontWeight: FontWeight.w600)),
      subtitle: Text(whenLabel(item['ts'])),
      trailing: Text(
        '${credit ? '−' : ''}${egp(amount.abs())}',
        style: TextStyle(fontWeight: FontWeight.w800, color: credit ? success : const Color(0xFF0F172A)),
      ),
    );
  }
}

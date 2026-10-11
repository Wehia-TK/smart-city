import 'package:flutter/material.dart';

import '../../api.dart';
import '../../ui.dart';
import '../../widgets/live_cards.dart';

class DeliveriesTab extends StatelessWidget {
  const DeliveriesTab({super.key, this.embedded = false});
  final bool embedded;

  Future<void> _respond(BuildContext context, Map d, bool approve) async {
    final res = await guard(context, () => api.post('/api/deliveries/${d['id']}/respond', {'approve': approve}));
    if (res != null && context.mounted) toast(context, approve ? 'Gate opened for the courier' : 'Delivery rejected');
  }

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      top: !embedded,
      child: Poller(
        path: '/api/deliveries',
        every: const Duration(seconds: 3),
        builder: (context, data) {
          final list = data == null ? <Map>[] : List<Map>.from(data as List);
          return ListView(
            padding: EdgeInsets.fromLTRB(16, embedded ? 4 : 12, 16, 24),
            children: [
              if (!embedded) const Text('Deliveries', style: TextStyle(fontSize: 26, fontWeight: FontWeight.w800)),
              const SizedBox(height: 4),
              const Text('When a courier arrives, security registers them and you decide here.',
                  style: TextStyle(color: Color(0xFF667085))),
              const SizedBox(height: 12),
              if (data == null)
                const Padding(padding: EdgeInsets.all(32), child: Center(child: CircularProgressIndicator()))
              else if (list.isEmpty)
                const EmptyState(Icons.inventory_2_outlined, 'No deliveries yet')
              else
                for (final d in list)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Card(
                      child: Padding(
                        padding: const EdgeInsets.all(14),
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Row(children: [
                            IconBadge(Icons.delivery_dining_rounded, color: d['status'] == 'pending' ? amber : brand),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                Text('${d['company']}${(d['courier'] as String).isNotEmpty ? ' · ${d['courier']}' : ''}',
                                    style: const TextStyle(fontWeight: FontWeight.w600)),
                                Text(
                                  d['status'] == 'pending'
                                      ? 'Waiting at the gate · ${whenLabel(d['created_at'])}'
                                      : '${whenLabel(d['created_at'])} · by ${d['decided_by']}',
                                  style: const TextStyle(fontSize: 13, color: Color(0xFF667085)),
                                ),
                              ]),
                            ),
                            StatusChip.forStatus(d['status'] as String),
                          ]),
                          if (d['status'] == 'pending') ...[
                            const SizedBox(height: 12),
                            Row(children: [
                              Expanded(
                                child: OutlinedButton(onPressed: () => _respond(context, d, false), child: const Text('Reject')),
                              ),
                              const SizedBox(width: 10),
                              Expanded(
                                child: FilledButton(onPressed: () => _respond(context, d, true), child: const Text('Let them in')),
                              ),
                            ]),
                          ],
                        ]),
                      ),
                    ),
                  ),
            ],
          );
        },
      ),
    );
  }
}

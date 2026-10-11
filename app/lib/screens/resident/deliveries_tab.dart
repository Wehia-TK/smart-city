import 'package:flutter/material.dart';

import '../../deliveries.dart';
import '../../ui.dart';
import '../../widgets/live_cards.dart';

class DeliveriesTab extends StatelessWidget {
  const DeliveriesTab({super.key, this.embedded = false});
  final bool embedded;

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      top: !embedded,
      child: Poller(
        path: '/api/deliveries',
        every: const Duration(seconds: 3),
        // Rebuild on poll results and on local answers (which show before the server confirms).
        builder: (context, data) => ValueListenableBuilder<int>(
          valueListenable: Deliveries.changes,
          builder: (context, _, _) {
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
                  for (final d in list) _DeliveryCard(d),
              ],
            );
          },
        ),
      ),
    );
  }
}

class _DeliveryCard extends StatelessWidget {
  const _DeliveryCard(this.d);
  final Map d;

  @override
  Widget build(BuildContext context) {
    final status = Deliveries.statusOf(d);
    final pending = status == 'pending';
    final busy = Deliveries.isBusy(d);
    final decidedBy = d['decided_by'];
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              IconBadge(Icons.delivery_dining_rounded, color: pending ? amber : brand),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('${d['company']}${(d['courier'] as String).isNotEmpty ? ' · ${d['courier']}' : ''}',
                      style: const TextStyle(fontWeight: FontWeight.w600)),
                  Text(
                    pending
                        ? 'Waiting at the gate · ${whenLabel(d['created_at'])}'
                        : busy
                            ? 'Sending your answer…'
                            : '${whenLabel(d['created_at'])}${decidedBy != null ? ' · by $decidedBy' : ''}',
                    style: const TextStyle(fontSize: 13, color: Color(0xFF667085)),
                  ),
                ]),
              ),
              if (busy)
                const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
              else
                StatusChip.forStatus(status),
            ]),
            if (pending) ...[
              const SizedBox(height: 12),
              Row(children: [
                Expanded(
                  child: OutlinedButton(
                    onPressed: busy ? null : () => Deliveries.respond(context, d, false),
                    child: const Text('Reject'),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: FilledButton(
                    onPressed: busy ? null : () => Deliveries.respond(context, d, true),
                    child: const Text('Let them in'),
                  ),
                ),
              ]),
            ],
          ]),
        ),
      ),
    );
  }
}

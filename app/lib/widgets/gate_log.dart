import 'package:flutter/material.dart';

import '../ui.dart';
import 'live_cards.dart';

/// Live list of gate decisions.
class GateLog extends StatelessWidget {
  const GateLog({super.key, this.limit = 50, this.shrinkWrap = false});
  final int limit;
  final bool shrinkWrap;

  @override
  Widget build(BuildContext context) => Poller(
        path: '/api/gate/events',
        every: const Duration(seconds: 2),
        builder: (_, data) {
          if (data == null) return const Center(child: CircularProgressIndicator());
          final events = List<Map>.from(data as List).take(limit).toList();
          if (events.isEmpty) return const EmptyState(Icons.history_rounded, 'No gate activity yet');
          return ListView.separated(
            shrinkWrap: shrinkWrap,
            physics: shrinkWrap ? const NeverScrollableScrollPhysics() : null,
            itemCount: events.length,
            separatorBuilder: (_, _) => const Divider(height: 1),
            itemBuilder: (_, i) => GateEventTile(events[i]),
          );
        },
      );
}

class GateEventTile extends StatelessWidget {
  const GateEventTile(this.e, {super.key});
  final Map e;

  @override
  Widget build(BuildContext context) {
    final granted = e['decision'] == 'granted';
    final kindIcon = switch (e['kind']) {
      'delivery' => Icons.delivery_dining_rounded,
      'manual' => Icons.touch_app_rounded,
      'club' => Icons.fitness_center_rounded,
      'parking' => Icons.local_parking_rounded,
      _ => Icons.qr_code_scanner_rounded,
    };
    final subject = (e['subject'] as String?) ?? '';
    return ListTile(
      leading: IconBadge(granted ? Icons.check_rounded : Icons.close_rounded, color: granted ? success : danger),
      title: Text(subject.isEmpty ? e['reason'] as String : subject, style: const TextStyle(fontWeight: FontWeight.w600)),
      subtitle: Text(subject.isEmpty ? (granted ? 'Granted' : 'Denied') : e['reason'] as String),
      trailing: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.end, children: [
        Icon(kindIcon, size: 16, color: const Color(0xFF98A2B3)),
        Text(whenLabel(e['ts']), style: const TextStyle(fontSize: 12, color: Color(0xFF667085))),
      ]),
    );
  }
}

import 'dart:async';

import 'package:flutter/material.dart';

import '../api.dart';
import '../sfx.dart';
import '../ui.dart';
import 'bar_chart.dart';
import 'live_cards.dart';

// ------------------------------------------------------------------ emergency alarm

/// Full-screen alarm for an active building alert. The siren repeats until the
/// resident confirms they're safe (or closes it to deal with it later).
Future<void> showEmergency(BuildContext context, Map alert) {
  return showGeneralDialog(
    context: context,
    barrierDismissible: false,
    barrierColor: Colors.black54,
    pageBuilder: (_, _, _) => _EmergencyScreen(alert),
  );
}

class _EmergencyScreen extends StatefulWidget {
  const _EmergencyScreen(this.alert);
  final Map alert;

  @override
  State<_EmergencyScreen> createState() => _EmergencyScreenState();
}

class _EmergencyScreenState extends State<_EmergencyScreen> with SingleTickerProviderStateMixin {
  late final AnimationController _pulse = AnimationController(vsync: this, duration: const Duration(milliseconds: 900))
    ..repeat(reverse: true);
  Timer? _siren;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    sfx('siren');
    _siren = Timer.periodic(const Duration(milliseconds: 1900), (_) => sfx('siren'));
  }

  @override
  void dispose() {
    _siren?.cancel();
    _pulse.dispose();
    super.dispose();
  }

  Future<void> _safe() async {
    setState(() => _busy = true);
    final res = await guard(context, () => api.post('/api/alerts/${widget.alert['id']}/safe'));
    if (!mounted) return;
    setState(() => _busy = false);
    if (res != null) {
      sfx('success');
      Navigator.pop(context);
      toast(context, 'Thanks. Management can see you\'re safe.');
    }
  }

  @override
  Widget build(BuildContext context) {
    final a = widget.alert;
    return AnimatedBuilder(
      animation: _pulse,
      builder: (_, child) => Container(color: Color.lerp(const Color(0xFF991B1B), const Color(0xFFDC2626), _pulse.value), child: child),
      child: SafeArea(
        child: Material(
          color: Colors.transparent,
          // Fills tall screens; scrolls instead of cutting off on short ones (landscape, small windows).
          child: LayoutBuilder(
            builder: (_, box) => SingleChildScrollView(
              padding: const EdgeInsets.all(24),
              child: ConstrainedBox(
                constraints: BoxConstraints(minHeight: box.maxHeight - 48),
                child: IntrinsicHeight(
                  child: Column(
                    children: [
                      const Spacer(),
                      const Icon(Icons.warning_amber_rounded, color: Colors.white, size: 96),
                      const SizedBox(height: 12),
                      Text(
                        '${(a['label'] as String).toUpperCase()} · BUILDING ${a['building']}',
                        textAlign: TextAlign.center,
                        style: const TextStyle(color: Colors.white, fontSize: 26, fontWeight: FontWeight.w900, letterSpacing: 1),
                      ),
                      const SizedBox(height: 14),
                      Text(
                        a['advice'] as String,
                        textAlign: TextAlign.center,
                        style: const TextStyle(color: Colors.white, fontSize: 17, height: 1.4),
                      ),
                      const SizedBox(height: 10),
                      Text('Detected by: ${a['source']}', style: const TextStyle(color: Colors.white70, fontSize: 13)),
                      const Spacer(),
                      SizedBox(
                        width: double.infinity,
                        height: 56,
                        child: FilledButton.icon(
                          style: FilledButton.styleFrom(backgroundColor: Colors.white, foregroundColor: const Color(0xFF991B1B)),
                          onPressed: _busy ? null : _safe,
                          icon: const Icon(Icons.verified_user_rounded),
                          label: const Text('I\'m safe', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
                        ),
                      ),
                      const SizedBox(height: 8),
                      TextButton(
                        onPressed: () => Navigator.pop(context),
                        child: const Text('Hide for now', style: TextStyle(color: Colors.white70)),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Red banner for active alerts (resident Home, security console, admin).
class AlertBanner extends StatelessWidget {
  const AlertBanner({super.key, this.onOpen});
  final void Function(Map alert)? onOpen;

  @override
  Widget build(BuildContext context) => Poller(
    path: '/api/alerts/active',
    every: const Duration(seconds: 3),
    builder: (_, data) {
      final alerts = data is List ? List<Map>.from(data) : <Map>[];
      if (alerts.isEmpty) return const SizedBox.shrink();
      return Column(
        children: [
          for (final a in alerts)
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: Material(
                color: const Color(0xFFDC2626),
                borderRadius: BorderRadius.circular(14),
                child: InkWell(
                  borderRadius: BorderRadius.circular(14),
                  onTap: onOpen == null ? null : () => onOpen!(a),
                  child: Padding(
                    padding: const EdgeInsets.all(14),
                    child: Row(
                      children: [
                        const Icon(Icons.warning_amber_rounded, color: Colors.white, size: 30),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                '${a['label']} · Building ${a['building']}',
                                style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w800, fontSize: 16),
                              ),
                              Text(
                                a['me_safe'] == true
                                    ? 'You\'re marked safe · ${a['safe_count']}/${a['affected']} residents accounted for'
                                    : '${a['safe_count']}/${a['affected']} residents marked safe',
                                style: const TextStyle(color: Colors.white70, fontSize: 13),
                              ),
                            ],
                          ),
                        ),
                        if (onOpen != null) const Icon(Icons.chevron_right_rounded, color: Colors.white),
                      ],
                    ),
                  ),
                ),
              ),
            ),
        ],
      );
    },
  );
}

// ------------------------------------------------------------------ announcements

class AnnouncementsList extends StatelessWidget {
  const AnnouncementsList({super.key, this.limit = 3});
  final int limit;

  @override
  Widget build(BuildContext context) => Poller(
    path: '/api/announcements',
    every: const Duration(seconds: 10),
    builder: (_, data) {
      final items = data is List ? List<Map>.from(data).take(limit).toList() : <Map>[];
      if (items.isEmpty) return const SizedBox.shrink();
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [const SectionTitle('From management'), for (final a in items) AnnouncementCard(a)],
      );
    },
  );
}

class AnnouncementCard extends StatelessWidget {
  const AnnouncementCard(this.a, {super.key, this.onDelete});
  final Map a;
  final VoidCallback? onDelete;

  @override
  Widget build(BuildContext context) {
    final important = a['priority'] == 'important';
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Card(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(14, 12, 6, 12),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              IconBadge(important ? Icons.priority_high_rounded : Icons.campaign_rounded, color: important ? amber : brand),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(a['title'] as String, style: const TextStyle(fontWeight: FontWeight.w700)),
                    if ((a['body'] as String).isNotEmpty) ...[
                      const SizedBox(height: 2),
                      Text(a['body'] as String, style: const TextStyle(fontSize: 13, color: Color(0xFF475467))),
                    ],
                    const SizedBox(height: 4),
                    Text(
                      '${a['author']} · ${whenLabel((a['created_at'] as num).round())}',
                      style: const TextStyle(fontSize: 11, color: Color(0xFF98A2B3)),
                    ),
                  ],
                ),
              ),
              if (onDelete != null) IconButton(tooltip: 'Delete', onPressed: onDelete, icon: const Icon(Icons.delete_outline_rounded)),
            ],
          ),
        ),
      ),
    );
  }
}

// ------------------------------------------------------------------ energy

/// Live unit energy use (simulated meter; an ESP32 with a current sensor later).
class EnergyCard extends StatelessWidget {
  const EnergyCard({super.key});

  @override
  Widget build(BuildContext context) => Poller(
    path: '/api/energy',
    every: const Duration(seconds: 2),
    builder: (_, d) {
      if (d is! Map) return const SizedBox.shrink();
      final p = d['power_w'] as Map;
      final kw = (p['total'] as num) / 1000;
      final history = List<Map>.from(d['history'] as List);
      return Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const IconBadge(Icons.bolt_rounded, color: Color(0xFFEA580C)),
                  const SizedBox(width: 10),
                  const Expanded(
                    child: Text('Energy', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
                  ),
                  Text(
                    '${kw.toStringAsFixed(2)} kW now',
                    style: const TextStyle(fontWeight: FontWeight.w800, color: Color(0xFFEA580C)),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  _Figure('Today', '${(d['kwh_today'] as num).toStringAsFixed(2)} kWh', egp(d['cost_today'] as num)),
                  _Figure('This month (est.)', '${d['month_kwh']} kWh', egp(d['month_cost'] as num)),
                ],
              ),
              const SizedBox(height: 12),
              Wrap(
                spacing: 6,
                runSpacing: 6,
                children: [
                  for (final (label, key) in const [('Always on', 'base'), ('Lights', 'lights'), ('AC', 'ac'), ('TV', 'tv')])
                    if ((p[key] as num) > 0)
                      Chip(
                        visualDensity: VisualDensity.compact,
                        label: Text('$label ${p[key]} W', style: const TextStyle(fontSize: 12)),
                      ),
                ],
              ),
              const SizedBox(height: 12),
              BarChart(
                height: 110,
                colors: const [Color(0xFFEA580C)],
                bars: [
                  for (var i = 0; i < history.length; i++)
                    Bar(
                      i == history.length - 1 ? 'Today' : dayLabel(DateTime.parse(history[i]['date'] as String)).split(' ').first,
                      [(history[i]['kwh'] as num).toDouble()],
                      highlight: i == history.length - 1,
                      caption: (history[i]['kwh'] as num).toStringAsFixed(1),
                    ),
                ],
              ),
              const SizedBox(height: 6),
              Text(
                '${d['note']} · readings are simulated until the unit meter is installed',
                style: const TextStyle(fontSize: 11, color: Color(0xFF98A2B3)),
              ),
            ],
          ),
        ),
      );
    },
  );
}

class _Figure extends StatelessWidget {
  const _Figure(this.label, this.value, this.caption);
  final String label, value, caption;

  @override
  Widget build(BuildContext context) => Expanded(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: const TextStyle(fontSize: 12, color: Color(0xFF667085))),
        Text(value, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
        Text(caption, style: const TextStyle(fontSize: 12, color: Color(0xFF667085))),
      ],
    ),
  );
}

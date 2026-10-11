import 'dart:async';

import 'package:flutter/material.dart';

import '../api.dart';
import '../ui.dart';

/// Polls an endpoint every [every] and rebuilds with the latest JSON.
class Poller extends StatefulWidget {
  const Poller({super.key, required this.path, required this.builder, this.every = const Duration(seconds: 4), this.onData});
  final String path;
  final Duration every;
  final Widget Function(BuildContext, dynamic data) builder;
  final void Function(dynamic data)? onData;

  @override
  State<Poller> createState() => _PollerState();
}

class _PollerState extends State<Poller> {
  dynamic _data;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _tick();
    _timer = Timer.periodic(widget.every, (_) => _tick());
  }

  Future<void> _tick() async {
    try {
      final d = await api.get(widget.path);
      if (!mounted) return;
      setState(() => _data = d);
      widget.onData?.call(d);
    } catch (_) {/* keep last value; the server may be restarting */}
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => widget.builder(context, _data);
}

class StatCard extends StatelessWidget {
  const StatCard({super.key, required this.icon, required this.label, required this.value, this.caption, this.color = brand});
  final IconData icon;
  final String label, value;
  final String? caption;
  final Color color;

  @override
  Widget build(BuildContext context) => Card(
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              IconBadge(icon, color: color, size: 32),
              const SizedBox(width: 8),
              Expanded(
                child: Text(label,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(color: Color(0xFF667085), fontWeight: FontWeight.w600, fontSize: 13)),
              ),
            ]),
            const SizedBox(height: 10),
            Text(value, style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w800, color: Color(0xFF0F172A))),
            if (caption != null)
              Text(caption!, style: const TextStyle(fontSize: 12, color: Color(0xFF667085))),
          ]),
        ),
      );
}

/// Parking availability: free spots overall and per lot.
class ParkingCard extends StatelessWidget {
  const ParkingCard({super.key, this.onData});
  final void Function(dynamic data)? onData;

  @override
  Widget build(BuildContext context) => Poller(
        path: '/api/parking',
        onData: onData,
        builder: (_, d) {
          if (d == null) return const StatCard(icon: Icons.local_parking_rounded, label: 'Parking', value: '—');
          final lots = List<Map>.from(d['lots'] as List? ?? []);
          final reserved = lots.fold<int>(0, (n, l) => n + (l['reserved'] as int));
          return StatCard(
            icon: Icons.local_parking_rounded,
            label: 'Parking free',
            value: '${d['free']} / ${d['total']}',
            caption: '${lots.map((l) => '${l['id']}: ${l['free']}').join(' · ')} · $reserved reserved',
            color: const Color(0xFF2563EB),
          );
        },
      );
}

/// Environmental readings with a status colour for air quality.
class EnvCard extends StatelessWidget {
  const EnvCard({super.key});

  @override
  Widget build(BuildContext context) => Poller(
        path: '/api/env',
        builder: (_, d) {
          if (d == null) return const StatCard(icon: Icons.thermostat_rounded, label: 'Environment', value: '—');
          final aqi = (d['aqi'] as num).toInt();
          final good = aqi < 50;
          return StatCard(
            icon: Icons.thermostat_rounded,
            label: 'Environment',
            value: '${d['temp_c']}°C',
            caption: '${d['humidity']}% humidity · AQI $aqi ${good ? 'good' : 'moderate'}',
            color: good ? success : amber,
          );
        },
      );
}

/// Detailed environment panel for the admin dashboard.
class EnvPanel extends StatelessWidget {
  const EnvPanel({super.key});

  @override
  Widget build(BuildContext context) => Poller(
        path: '/api/env',
        every: const Duration(seconds: 3),
        builder: (_, d) {
          String v(String k, String unit) => d == null ? '—' : '${d[k]}$unit';
          return Wrap(spacing: 12, runSpacing: 12, children: [
            for (final (icon, label, key, unit, color) in [
              (Icons.thermostat_rounded, 'Temperature', 'temp_c', '°C', const Color(0xFFEA580C)),
              (Icons.water_drop_rounded, 'Humidity', 'humidity', '%', const Color(0xFF0284C7)),
              (Icons.air_rounded, 'Air quality (AQI)', 'aqi', '', success),
              (Icons.gas_meter_rounded, 'Gas (MQ-135)', 'gas_ppm', ' ppm', const Color(0xFF7C3AED)),
            ])
              SizedBox(width: 200, child: StatCard(icon: icon, label: label, value: v(key, unit), color: color)),
          ]);
        },
      );
}

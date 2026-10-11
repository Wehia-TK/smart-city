import 'package:flutter/material.dart';
import 'package:qr_flutter/qr_flutter.dart';

import '../api.dart';
import '../ui.dart';

/// Details of a car tapped at the gate in the 3D view. For passes it shows the pass QR and,
/// for the guard, "Check pass" (the same check as scanning that QR) and a manual open.
Future<void> showGateCarSheet(BuildContext context, Map<String, dynamic> car,
    {Future<void> Function(String token)? onCheck, Future<void> Function()? onOpenGate}) {
  return showModalBottomSheet(
    context: context,
    isScrollControlled: true,
    showDragHandle: true,
    builder: (_) => _GateCarSheet(car: car, onCheck: onCheck, onOpenGate: onOpenGate),
  );
}

class _GateCarSheet extends StatefulWidget {
  const _GateCarSheet({required this.car, this.onCheck, this.onOpenGate});
  final Map<String, dynamic> car;
  final Future<void> Function(String token)? onCheck;
  final Future<void> Function()? onOpenGate;

  @override
  State<_GateCarSheet> createState() => _GateCarSheetState();
}

class _GateCarSheetState extends State<_GateCarSheet> {
  Map<String, dynamic>? _pass;
  String? _error;

  String get _id => widget.car['id'] as String;
  bool get _isPass => _id.startsWith('p:');

  @override
  void initState() {
    super.initState();
    if (_isPass) {
      api.get('/api/gate/pass/${_id.substring(2)}').then((p) {
        if (mounted) setState(() => _pass = Map<String, dynamic>.from(p as Map));
      }).catchError((e) {
        if (mounted) setState(() => _error = e.toString());
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = widget.car;
    final kind = c['kind'] as String? ?? '';
    final title = kind == 'ride'
        ? '${c['company']} ride'
        : kind == 'delivery'
            ? '${c['company']} courier'
            : 'Visitor';
    final waiting = c['state'] == 'wait' || c['state'] == 'arrive';
    final p = _pass;
    return SingleChildScrollView(
      padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(context).viewInsets.bottom + 20),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          IconBadge(kind == 'delivery' ? Icons.delivery_dining_rounded : kind == 'ride' ? Icons.local_taxi_rounded : Icons.person_rounded,
              color: kind == 'delivery' ? amber : brand, size: 48),
          const SizedBox(width: 12),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(title, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
              Text(
                [
                  if ((c['name'] as String? ?? '').isNotEmpty) c['name'],
                  if ((c['plate'] as String? ?? '').isNotEmpty) iso(c['plate']),
                  'to ${c['unit']}',
                ].join(' · '),
                style: const TextStyle(color: Color(0xFF667085)),
              ),
            ]),
          ),
          StatusChip(waiting ? 'At the gate' : 'Inside', waiting ? amber : success),
        ]),
        const SizedBox(height: 16),
        if (kind == 'delivery')
          const Card(
            child: ListTile(
              leading: Icon(Icons.hourglass_top_rounded, color: amber),
              title: Text('Waiting for the resident to answer'),
              subtitle: Text('The barrier opens automatically if they let the courier in.'),
            ),
          )
        else if (_error != null)
          Text(_error!, style: const TextStyle(color: danger))
        else if (p == null)
          const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator()))
        else ...[
          Center(
            child: Container(
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(16), border: Border.all(color: const Color(0xFFE4E7EC))),
              child: QrImageView(data: p['token'] as String, size: 200),
            ),
          ),
          const SizedBox(height: 8),
          Text(
            '${p['status'] == 'active' ? 'Valid' : (p['status'] as String).toUpperCase()} · until ${whenLabel(p['valid_to'])}'
            '${p['single_use'] == true ? ' · single use' : ''} · invited by ${p['created_by_name']}',
            textAlign: TextAlign.center,
            style: const TextStyle(fontSize: 13, color: Color(0xFF667085)),
          ),
          if (widget.onCheck != null && waiting) ...[
            const SizedBox(height: 14),
            FilledButton.icon(
              onPressed: () {
                Navigator.pop(context);
                widget.onCheck!(p['token'] as String);
              },
              icon: const Icon(Icons.qr_code_scanner_rounded),
              label: const Text('Check pass'),
            ),
          ],
        ],
        if (widget.onOpenGate != null && waiting) ...[
          const SizedBox(height: 10),
          OutlinedButton.icon(
            onPressed: () {
              Navigator.pop(context);
              widget.onOpenGate!();
            },
            icon: const Icon(Icons.door_sliding_rounded),
            label: const Text('Open gate manually'),
          ),
        ],
      ]),
    );
  }
}

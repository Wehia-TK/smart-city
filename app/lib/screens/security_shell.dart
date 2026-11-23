import 'dart:async';

import 'package:flutter/material.dart';

import '../api.dart';
import '../embed/html_frame.dart';
import '../sfx.dart';
import '../ui.dart';
import '../widgets/community.dart';
import '../widgets/compound_map.dart';
import '../widgets/gate_car_sheet.dart';
import '../widgets/gate_log.dart';
import '../widgets/live_cards.dart';

/// Gate security console: QR scanner, courier registration and the gate log.
class SecurityShell extends StatefulWidget {
  const SecurityShell({super.key, required this.onSignOut});
  final VoidCallback onSignOut;

  @override
  State<SecurityShell> createState() => _SecurityShellState();
}

class _SecurityShellState extends State<SecurityShell> {
  int _tab = 0;

  @override
  Widget build(BuildContext context) {
    final wide = MediaQuery.of(context).size.width >= 900;
    const destinations = [
      (Icons.qr_code_scanner_rounded, 'Gate'),
      (Icons.delivery_dining_rounded, 'Deliveries'),
      (Icons.history_rounded, 'Gate log'),
    ];
    final body = IndexedStack(index: _tab, children: [_GatePage(active: _tab == 0), const _DeliveriesPage(), const _LogPage()]);
    final title = Row(children: [
      const Icon(Icons.shield_rounded, color: brand),
      const SizedBox(width: 8),
      Text('Gate security · ${api.user!['name']}'),
    ]);
    final signOut = Row(mainAxisSize: MainAxisSize.min, children: [
      const SoundToggle(),
      IconButton(tooltip: 'Switch account', onPressed: widget.onSignOut, icon: const Icon(Icons.logout_rounded)),
    ]);

    if (!wide) {
      return Scaffold(
        appBar: AppBar(title: title, actions: [signOut]),
        body: body,
        bottomNavigationBar: NavigationBar(
          selectedIndex: _tab,
          onDestinationSelected: (i) => setState(() => _tab = i),
          destinations: [for (final (i, l) in destinations) NavigationDestination(icon: Icon(i), label: l)],
        ),
      );
    }
    return Scaffold(
      appBar: AppBar(title: title, actions: [signOut, const SizedBox(width: 8)]),
      body: Row(children: [
        NavigationRail(
          selectedIndex: _tab,
          onDestinationSelected: (i) => setState(() => _tab = i),
          labelType: NavigationRailLabelType.all,
          backgroundColor: Colors.white,
          destinations: [for (final (i, l) in destinations) NavigationRailDestination(icon: Icon(i), label: Text(l))],
        ),
        const VerticalDivider(width: 1),
        Expanded(child: body),
      ]),
    );
  }
}

// ------------------------------------------------------------------ gate

class _GatePage extends StatefulWidget {
  const _GatePage({required this.active});
  final bool active;

  @override
  State<_GatePage> createState() => _GatePageState();
}

class _GatePageState extends State<_GatePage> {
  final _scanner = HtmlFrameController();
  final _map = HtmlFrameController();
  final _manual = TextEditingController();
  Map? _last;
  bool _busy = false;
  // 'gate', 'clubhouse' (the same personal QR checks members into the gym) or a parking lot
  // gate 'P1', which only opens for a reservation inside that lot.
  String _location = 'gate';

  void _setLocation(String l) {
    setState(() { _location = l; _last = null; });
    _map.send({'type': 'focus', 'target': l});
  }

  Future<void> _check(String token) async {
    if (_busy || token.trim().isEmpty) return;
    _busy = true;
    sfx('scan');
    final res = await guard(context, () => api.post('/api/gate/scan', {'token': token.trim(), 'location': _location}));
    _busy = false;
    if (res == null || !mounted) return;
    setState(() => _last = res as Map);
    final granted = res['decision'] == 'granted';
    sfx(granted ? 'granted' : 'denied');
    _scanner.send({'type': 'status', 'text': granted ? 'Access granted' : 'Access denied: ${res['reason']}'});
  }

  Future<void> _openManually() async {
    final res = await guard(context, () => api.post('/api/gate/open', {'reason': 'Opened manually by security'}));
    if (res != null && mounted) {
      sfx('granted');
      setState(() => _last = res as Map);
    }
  }

  @override
  Widget build(BuildContext context) {
    final wide = MediaQuery.of(context).size.width >= 1100;
    final scanner = Card(
      clipBehavior: Clip.antiAlias,
      child: AspectRatio(
        aspectRatio: 4 / 3,
        child: HtmlFrame(
          src: 'scanner/scanner.html',
          allowCamera: true,
          controller: _scanner,
          onMessage: (m) {
            if (m['type'] == 'scan') _check(m['token'] as String);
          },
        ),
      ),
    );
    final side = Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      const Text('Scanner location', style: TextStyle(fontWeight: FontWeight.w600, color: Color(0xFF344054))),
      const SizedBox(height: 6),
      Wrap(spacing: 8, runSpacing: 8, children: [
        for (final (v, icon, l) in const [
          ('gate', Icons.door_sliding_rounded, 'Main gate'),
          ('clubhouse', Icons.fitness_center_rounded, 'Clubhouse'),
          ('P1', Icons.local_parking_rounded, 'Parking P1'),
        ])
          ChoiceChip(avatar: Icon(icon, size: 18), label: Text(l), selected: _location == v, onSelected: (_) => _setLocation(v)),
      ]),
      const _BarrierFaults(),
      const SizedBox(height: 12),
      _ResultCard(_last, location: _location),
      if (_location == 'gate') ...[
        const SizedBox(height: 12),
        FilledButton.tonalIcon(
          onPressed: _openManually,
          icon: const Icon(Icons.door_sliding_rounded),
          label: const Text('Open gate manually'),
        ),
      ],
      const SizedBox(height: 12),
      TextField(
        controller: _manual,
        onSubmitted: _check,
        decoration: InputDecoration(
          labelText: 'Or paste a pass code',
          suffixIcon: IconButton(icon: const Icon(Icons.send_rounded), onPressed: () => _check(_manual.text)),
        ),
      ),
      const SizedBox(height: 12),
      Card(
        clipBehavior: Clip.antiAlias,
        child: SizedBox(
          height: 300,
          child: CompoundMap(
            controller: _map,
            active: widget.active,
            focusGate: true,
            onCarTap: (car) => showGateCarSheet(context, car, onCheck: _check, onOpenGate: _openManually),
          ),
        ),
      ),
      const Padding(
        padding: EdgeInsets.only(top: 6),
        child: Text('Live map: tap a waiting car to see its pass. Choosing a scanner location moves the camera there.', style: TextStyle(fontSize: 12, color: Color(0xFF667085))),
      ),
    ]);

    return ListView(padding: const EdgeInsets.all(16), children: [
      const AlertBanner(),
      if (wide)
        Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Expanded(flex: 3, child: scanner),
          const SizedBox(width: 16),
          Expanded(flex: 2, child: side),
        ])
      else ...[
        scanner,
        const SizedBox(height: 12),
        side,
      ],
      const SectionTitle('Recent activity'),
      const Card(clipBehavior: Clip.antiAlias, child: GateLog(limit: 8, shrinkWrap: true)),
    ]);
  }
}

class _ResultCard extends StatelessWidget {
  const _ResultCard(this.result, {required this.location});
  final Map? result;
  final String location;

  @override
  Widget build(BuildContext context) {
    if (result == null) {
      return const Card(
        child: Padding(
          padding: EdgeInsets.all(24),
          child: Column(children: [
            IconBadge(Icons.qr_code_scanner_rounded, size: 56),
            SizedBox(height: 12),
            Text('Waiting for a pass', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
            Text('Hold a resident, visitor or ride QR up to the camera.\nAt the clubhouse, residents show their personal pass.\n'
                'At a parking lot, only a reservation for that lot opens the barrier.',
                textAlign: TextAlign.center, style: TextStyle(color: Color(0xFF667085))),
          ]),
        ),
      );
    }
    final granted = result!['decision'] == 'granted';
    final color = granted ? success : danger;
    final subject = (result!['subject'] as String?) ?? '';
    return Card(
      color: color,
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(children: [
          Icon(granted ? Icons.check_circle_rounded : Icons.cancel_rounded, color: Colors.white, size: 64),
          const SizedBox(height: 8),
          Text(switch (location) {
                'clubhouse' => granted ? 'WELCOME TO THE CLUB' : 'NO CLUB ACCESS',
                'P1' => granted ? 'BARRIER UP · ${result!['spot']}' : 'NO ENTRY TO $location',
                _ => granted ? 'ACCESS GRANTED' : 'ACCESS DENIED',
              },
              textAlign: TextAlign.center,
              style: const TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.w900, letterSpacing: 1)),
          if (subject.isNotEmpty)
            Text(subject, style: const TextStyle(color: Colors.white, fontSize: 18, fontWeight: FontWeight.w600),
                textAlign: TextAlign.center),
          Text(result!['reason'] as String, style: const TextStyle(color: Colors.white70), textAlign: TextAlign.center),
        ]),
      ),
    );
  }
}

// ------------------------------------------------------------------ deliveries

class _DeliveriesPage extends StatefulWidget {
  const _DeliveriesPage();

  @override
  State<_DeliveriesPage> createState() => _DeliveriesPageState();
}

class _DeliveriesPageState extends State<_DeliveriesPage> {
  final _unit = TextEditingController(text: 'C-302');
  final _courier = TextEditingController();
  String _company = 'Talabat';
  bool _busy = false;

  Future<void> _register() async {
    setState(() => _busy = true);
    final res = await guard(context,
        () => api.post('/api/deliveries', {'unit': _unit.text, 'company': _company, 'courier': _courier.text.trim()}));
    if (!mounted) return;
    setState(() => _busy = false);
    if (res != null) {
      _courier.clear();
      sfx('notify');
      toast(context, 'Resident of ${res['unit']} notified. Waiting for their answer.');
    }
  }

  @override
  Widget build(BuildContext context) => ListView(padding: const EdgeInsets.all(16), children: [
        PhoneWidth(
          maxWidth: 640,
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  const Text('Courier at the gate', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
                  const SizedBox(height: 4),
                  const Text('The resident gets a notification and approves or rejects.',
                      style: TextStyle(color: Color(0xFF667085))),
                  const SizedBox(height: 16),
                  Wrap(spacing: 8, runSpacing: 8, children: [
                    for (final c in const ['Talabat', 'Amazon', 'Noon', 'Breadfast', 'Other'])
                      ChoiceChip(label: Text(c), selected: _company == c, onSelected: (_) => setState(() => _company = c)),
                  ]),
                  const SizedBox(height: 12),
                  Row(children: [
                    Expanded(child: TextField(controller: _unit, decoration: const InputDecoration(labelText: 'Unit'))),
                    const SizedBox(width: 12),
                    Expanded(
                      flex: 2,
                      child: TextField(controller: _courier, decoration: const InputDecoration(labelText: 'Courier name (optional)')),
                    ),
                  ]),
                  const SizedBox(height: 12),
                  FilledButton.icon(
                    onPressed: _busy ? null : _register,
                    icon: const Icon(Icons.notifications_active_rounded),
                    label: const Text('Notify resident'),
                  ),
                ]),
              ),
            ),
            const SectionTitle('Today'),
            Poller(
              path: '/api/deliveries',
              every: const Duration(seconds: 2),
              builder: (_, data) {
                final list = data == null ? <Map>[] : List<Map>.from(data as List);
                if (list.isEmpty) return const EmptyState(Icons.inventory_2_outlined, 'No deliveries');
                return Card(
                  clipBehavior: Clip.antiAlias,
                  child: Column(children: [
                    for (final d in list.take(15))
                      ListTile(
                        leading: IconBadge(Icons.delivery_dining_rounded, color: d['status'] == 'pending' ? amber : brand),
                        title: Text('${d['company']} → ${d['unit']}', style: const TextStyle(fontWeight: FontWeight.w600)),
                        subtitle: Text([
                          if ((d['courier'] as String).isNotEmpty) d['courier'],
                          whenLabel(d['created_at']),
                          if (d['decided_by'] != null) 'by ${d['decided_by']}',
                        ].join(' · ')),
                        trailing: StatusChip.forStatus(d['status'] as String),
                      ),
                  ]),
                );
              },
            ),
          ]),
        ),
      ]);
}

// ------------------------------------------------------------------ log

class _LogPage extends StatelessWidget {
  const _LogPage();

  @override
  Widget build(BuildContext context) => const Padding(
        padding: EdgeInsets.all(16),
        child: Card(clipBehavior: Clip.antiAlias, child: GateLog()),
      );
}


/// Warns the guard when the access node reports a barrier sensor blocked for over a minute
/// (the arm stays up rather than lowering onto a car).
class _BarrierFaults extends StatefulWidget {
  const _BarrierFaults();

  @override
  State<_BarrierFaults> createState() => _BarrierFaultsState();
}

class _BarrierFaultsState extends State<_BarrierFaults> {
  Timer? _timer;
  List<String> _faults = const [];

  @override
  void initState() {
    super.initState();
    _load();
    _timer = Timer.periodic(const Duration(seconds: 5), (_) => _load());
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final p = await api.get('/api/parking') as Map;
      final faults = <String>[
        if (p['gate_barrier_fault'] == true) 'Main gate sensor blocked, check the lane',
        for (final l in (p['lots'] as List? ?? const []))
          if ((l as Map)['barrier_fault'] == true) '${l['id']} barrier sensor blocked, check the lane',
      ];
      if (mounted) setState(() => _faults = faults);
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        for (final f in _faults)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Row(children: [
              const Icon(Icons.warning_amber_rounded, color: danger, size: 20),
              const SizedBox(width: 6),
              Expanded(child: Text(f, style: const TextStyle(color: danger, fontWeight: FontWeight.w700))),
            ]),
          ),
      ]);
}

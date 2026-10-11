import 'package:flutter/material.dart';

import '../../api.dart';
import '../../sfx.dart';
import '../../ui.dart';
import '../../widgets/qr_dialog.dart';

/// Parking. Every unit has its own space (underground garage, or the villa's driveway) with
/// nothing to book. Gated lots P1/P2 take free reservations: one for the household and one
/// per active visitor pass. The open lot P3 by the main gate needs no reservation at all.
class ParkingTab extends StatefulWidget {
  const ParkingTab({super.key});

  @override
  State<ParkingTab> createState() => _ParkingTabState();
}

class _ParkingTabState extends State<ParkingTab> {
  List<Map<String, dynamic>>? _items;
  Map? _parking;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final r = await Future.wait([api.get('/api/parking/reservations'), api.get('/api/parking')]);
      if (mounted) {
        setState(() {
          _items = List<Map<String, dynamic>>.from(r[0] as List);
          _parking = r[1] as Map;
        });
      }
    } catch (_) {}
  }

  static bool isLive(Map r) => const ['reserved', 'parked', 'upcoming'].contains(r['status']);

  Future<void> _reserve() async {
    final live = _items?.where(isLive).toList() ?? [];
    final created = await showModalBottomSheet<Map<String, dynamic>>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => _ReserveSheet(
        lots: List<Map>.from(_parking?['lots'] as List? ?? []),
        householdTaken: live.any((r) => r['pass_id'] == null),
        visitorsWithSpot: {for (final r in live) if (r['pass_id'] != null) r['pass_id'] as String},
      ),
    );
    if (created == null || !mounted) return;
    await _load();
    if (mounted) _qr(created);
  }

  void _qr(Map r) {
    final guest = (r['guest_name'] as String).isNotEmpty;
    showQrDialog(context,
        title: 'Parking ${r['lot']} · spot ${r['spot']}',
        subtitle: '${guest ? r['guest_name'] : 'Your household'} · ${timeOf(fromEpoch(r['start']))}–${timeOf(fromEpoch(r['end']))}. '
            '${guest ? 'Their visitor pass also opens the ${r['lot']} barrier.' : 'Your personal pass also opens the ${r['lot']} barrier.'}',
        path: '/api/parking/reservations/${r['id']}/qr');
  }

  Future<void> _end(Map r) async {
    final entered = r['status'] == 'parked';
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        title: Text(entered ? 'End parking now?' : 'Cancel this reservation?'),
        content: Text('Spot ${r['spot']} is released for someone else.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Keep it')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: Text(entered ? 'End now' : 'Cancel reservation')),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    if (await guard(context, () => api.delete('/api/parking/reservations/${r['id']}')) != null) {
      sfx('success');
      _load();
    }
  }

  @override
  Widget build(BuildContext context) {
    final items = _items;
    final live = items?.where(isLive).toList() ?? [];
    final past = items?.where((r) => !isLive(r)).take(6).toList() ?? [];
    final home = _parking?['home'] as Map?;
    final open = List<Map>.from(_parking?['lots'] as List? ?? []).where((l) => l['gated'] == false).firstOrNull;
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 4, 16, 24), children: [
        // own space
        Card(
          color: const Color(0xFF1E3A8A),
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Row(children: [
              Icon(home?['type'] == 'driveway' ? Icons.house_rounded : Icons.garage_rounded, color: Colors.white, size: 40),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  const Text('Your own parking', style: TextStyle(color: Colors.white70, fontSize: 12)),
                  Text(home?['spot'] as String? ?? '…',
                      style: const TextStyle(color: Colors.white, fontSize: 20, fontWeight: FontWeight.w800)),
                  Text('${home?['label'] ?? ''} · always yours, nothing to book',
                      style: const TextStyle(color: Colors.white70, fontSize: 12)),
                ]),
              ),
            ]),
          ),
        ),
        const SizedBox(height: 10),
        // open lot
        if (open != null)
          Card(
            child: ListTile(
              leading: const IconBadge(Icons.local_parking_rounded, color: success),
              title: Text(open['name'] as String, style: const TextStyle(fontWeight: FontWeight.w700)),
              subtitle: const Text('Open to everyone. No barrier, no reservation.'),
              trailing: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.end, children: [
                Text('${open['free']}', style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800, color: success)),
                Text('of ${open['total']} free', style: const TextStyle(fontSize: 11, color: Color(0xFF667085))),
              ]),
            ),
          ),
        const SectionTitle('Reserved spots in P1 / P2'),
        const Padding(
          padding: EdgeInsets.fromLTRB(4, 0, 4, 10),
          child: Text('Free. One for your household, plus one for each visitor you\'ve invited. '
              'The lot barrier only opens for a reservation in that lot.',
              style: TextStyle(fontSize: 12, color: Color(0xFF667085))),
        ),
        FilledButton.icon(onPressed: _reserve, icon: const Icon(Icons.add_rounded), label: const Text('Reserve a spot')),
        const SizedBox(height: 12),
        if (items == null)
          const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator()))
        else if (live.isEmpty)
          const EmptyState(Icons.local_parking_rounded, 'No reserved spots.\nHave a visitor coming? Reserve one for them.')
        else
          for (final r in live) _ReservationCard(r, onQr: () => _qr(r), onEnd: () => _end(r)),
        if (past.isNotEmpty) ...[
          const SectionTitle('Earlier'),
          Card(
            clipBehavior: Clip.antiAlias,
            child: Column(children: [
              for (final r in past)
                ListTile(
                  dense: true,
                  leading: const Icon(Icons.local_parking_rounded, color: Color(0xFF98A2B3)),
                  title: Text('${r['lot']} · ${r['spot']} · ${(r['guest_name'] as String).isEmpty ? 'Household' : r['guest_name']}'),
                  subtitle: Text(whenLabel(r['start'])),
                  trailing: StatusChip.forStatus(r['status'] as String),
                ),
            ]),
          ),
        ],
      ]),
    );
  }
}

class _ReservationCard extends StatelessWidget {
  const _ReservationCard(this.r, {required this.onQr, required this.onEnd});
  final Map r;
  final VoidCallback onQr, onEnd;

  @override
  Widget build(BuildContext context) {
    final status = r['status'] as String;
    final (label, color) = switch (status) {
      'parked' => ('Parked', success),
      'upcoming' => ('Starts ${timeOf(fromEpoch(r['start']))}', const Color(0xFF6366F1)),
      _ => ('Reserved', const Color(0xFF2563EB)),
    };
    final guest = r['guest_name'] as String;
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [
              Container(
                width: 56,
                height: 56,
                decoration: BoxDecoration(color: const Color(0xFF2563EB), borderRadius: BorderRadius.circular(12)),
                child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                  Text(r['lot'] as String, style: const TextStyle(color: Colors.white70, fontSize: 11, fontWeight: FontWeight.w700)),
                  Text((r['spot'] as String).split('-').last,
                      style: const TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.w900)),
                ]),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(guest.isEmpty ? 'Household spot' : 'Visitor: $guest',
                      style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
                  Text('${timeOf(fromEpoch(r['start']))}–${timeOf(fromEpoch(r['end']))} · ${remaining(r['end'])}',
                      style: const TextStyle(color: Color(0xFF667085))),
                  Text(r['lot_name'] as String, style: const TextStyle(color: Color(0xFF667085), fontSize: 12)),
                ]),
              ),
              StatusChip(label, color),
            ]),
            const SizedBox(height: 12),
            Row(children: [
              Expanded(
                child: FilledButton.tonalIcon(onPressed: onQr, icon: const Icon(Icons.qr_code_2_rounded), label: const Text('Barrier QR')),
              ),
              const SizedBox(width: 8),
              OutlinedButton(onPressed: onEnd, child: Text(status == 'parked' ? 'End' : 'Cancel')),
            ]),
          ]),
        ),
      ),
    );
  }
}

class _ReserveSheet extends StatefulWidget {
  const _ReserveSheet({required this.lots, required this.householdTaken, required this.visitorsWithSpot});
  final List<Map> lots;
  final bool householdTaken;
  final Set<String> visitorsWithSpot;

  @override
  State<_ReserveSheet> createState() => _ReserveSheetState();
}

class _ReserveSheetState extends State<_ReserveSheet> {
  String _lot = 'P1';
  double _startIn = 0;
  int _hours = 2;
  List<Map> _visitors = [];
  String? _for;           // null = household, otherwise a visitor pass id
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    api.get('/api/passes').then((list) {
      if (!mounted) return;
      setState(() {
        _visitors = List<Map>.from(list as List)
            .where((p) => p['type'] == 'visitor' && p['status'] == 'active' && !widget.visitorsWithSpot.contains(p['id']))
            .toList();
        if (widget.householdTaken && _visitors.isNotEmpty) _for = _visitors.first['id'] as String;
      });
    }).catchError((_) {});
  }

  bool get _canSubmit => _for != null || !widget.householdTaken;

  Future<void> _submit() async {
    setState(() => _busy = true);
    final res = await guard(context, () => api.post('/api/parking/reservations', {
          'lot': _lot,
          'hours': _hours,
          'start_in_hours': _startIn,
          'pass_id': ?_for,
        }));
    if (!mounted) return;
    setState(() => _busy = false);
    if (res != null) {
      sfx('success');
      toast(context, 'Spot ${res['spot']} reserved in ${res['lot']}');
      Navigator.pop(context, Map<String, dynamic>.from(res as Map));
    }
  }

  @override
  Widget build(BuildContext context) {
    final visitor = _visitors.where((v) => v['id'] == _for).firstOrNull;
    return SingleChildScrollView(
      padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(context).viewInsets.bottom + 20),
      child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        const Text('Reserve a parking spot', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
        const Text('Free · the barrier opens for this reservation only', style: TextStyle(color: Color(0xFF667085))),
        const SizedBox(height: 16),
        const Text('Who is it for?', style: TextStyle(fontWeight: FontWeight.w600)),
        const SizedBox(height: 6),
        Wrap(spacing: 8, runSpacing: 8, children: [
          ChoiceChip(
            avatar: const Icon(Icons.home_rounded, size: 18),
            label: Text(widget.householdTaken ? 'Household (already reserved)' : 'My household'),
            selected: _for == null,
            onSelected: widget.householdTaken ? null : (_) => setState(() => _for = null),
          ),
          for (final v in _visitors)
            ChoiceChip(
              avatar: const Icon(Icons.person_rounded, size: 18),
              label: Text('${v['name']} · until ${timeOf(fromEpoch(v['valid_to']))}'),
              selected: _for == v['id'],
              onSelected: (_) => setState(() => _for = v['id'] as String),
            ),
        ]),
        if (_visitors.isEmpty)
          const Padding(
            padding: EdgeInsets.only(top: 6),
            child: Text('Invite a visitor under Passes to reserve a spot for them.',
                style: TextStyle(fontSize: 12, color: Color(0xFF667085))),
          ),
        const SizedBox(height: 16),
        Row(children: [
          for (final (id, name) in const [('P1', 'By the clubhouse'), ('P2', 'By the market')]) ...[
            Expanded(
              child: _LotOption(
                id: id,
                name: name,
                free: widget.lots.where((l) => l['id'] == id).map((l) => l['free'] as int).firstOrNull,
                selected: _lot == id,
                onTap: () => setState(() => _lot = id),
              ),
            ),
            if (id == 'P1') const SizedBox(width: 10),
          ],
        ]),
        const SizedBox(height: 16),
        const Text('Starts', style: TextStyle(fontWeight: FontWeight.w600)),
        const SizedBox(height: 6),
        Wrap(spacing: 8, children: [
          for (final (v, l) in const [(0.0, 'Now'), (1.0, 'In 1 hour'), (3.0, 'In 3 hours'), (24.0, 'Tomorrow')])
            ChoiceChip(label: Text(l), selected: _startIn == v, onSelected: (_) => setState(() => _startIn = v)),
        ]),
        const SizedBox(height: 12),
        const Text('For how long', style: TextStyle(fontWeight: FontWeight.w600)),
        const SizedBox(height: 6),
        Wrap(spacing: 8, children: [
          for (final h in const [1, 2, 4, 8, 24])
            ChoiceChip(label: Text('$h h'), selected: _hours == h, onSelected: (_) => setState(() => _hours = h)),
        ]),
        if (visitor != null)
          Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Text('Ends by ${timeOf(fromEpoch(visitor['valid_to']))} at the latest, when ${visitor['name']}\'s pass expires.',
                style: const TextStyle(fontSize: 12, color: Color(0xFF667085))),
          ),
        const SizedBox(height: 18),
        FilledButton(
          onPressed: _busy || !_canSubmit ? null : _submit,
          child: Text(!_canSubmit
              ? 'Invite a visitor first'
              : 'Reserve in $_lot for ${visitor == null ? 'my household' : visitor['name']}'),
        ),
      ]),
    );
  }
}

class _LotOption extends StatelessWidget {
  const _LotOption({required this.id, required this.name, required this.free, required this.selected, required this.onTap});
  final String id, name;
  final int? free;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: onTap,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 150),
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            color: selected ? const Color(0xFFEFF6FF) : Colors.white,
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: selected ? const Color(0xFF2563EB) : const Color(0xFFE4E7EC), width: selected ? 2 : 1),
          ),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('Parking $id', style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16)),
            Text(name, style: const TextStyle(color: Color(0xFF667085), fontSize: 12)),
            const SizedBox(height: 6),
            Text(free == null ? '…' : '$free free now',
                style: TextStyle(color: (free ?? 1) > 0 ? success : danger, fontWeight: FontWeight.w700, fontSize: 13)),
          ]),
        ),
      );
}

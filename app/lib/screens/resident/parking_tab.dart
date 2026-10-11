import 'package:flutter/material.dart';

import '../../api.dart';
import '../../sfx.dart';
import '../../ui.dart';
import '../../widgets/qr_dialog.dart';

/// Reserved parking. Lots P1 and P2 are gated: the barrier only opens for a QR with a
/// reservation inside that lot. Each reservation is billed to the unit by the hour.
class ParkingTab extends StatefulWidget {
  const ParkingTab({super.key});

  @override
  State<ParkingTab> createState() => _ParkingTabState();
}

class _ParkingTabState extends State<ParkingTab> {
  List<Map<String, dynamic>>? _items;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final list = List<Map<String, dynamic>>.from(await api.get('/api/parking/reservations') as List);
      if (mounted) setState(() => _items = list);
    } catch (_) {}
  }

  static bool isLive(Map r) => const ['reserved', 'parked', 'upcoming'].contains(r['status']);

  Future<void> _reserve() async {
    final created = await showModalBottomSheet<Map<String, dynamic>>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => const _ReserveSheet(),
    );
    if (created == null || !mounted) return;
    await _load();
    if (mounted) _qr(created);
  }

  void _qr(Map r) => showQrDialog(context,
      title: 'Parking ${r['lot']} · spot ${r['spot']}',
      subtitle: '${(r['guest_name'] as String).isEmpty ? r['user_name'] : r['guest_name']} · '
          '${timeOf(fromEpoch(r['start']))}–${timeOf(fromEpoch(r['end']))}. Show at the ${r['lot']} barrier.',
      path: '/api/parking/reservations/${r['id']}/qr');

  Future<void> _end(Map r) async {
    final entered = r['status'] == 'parked';
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        title: Text(entered ? 'End parking now?' : 'Cancel this reservation?'),
        content: Text(entered
            ? 'Spot ${r['spot']} is released. The ${egp(r['price'] as num)} already billed stays on your account.'
            : 'You get a full refund of ${egp(r['price'] as num)} on your bill.'),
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
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 4, 16, 24), children: [
        Card(
          color: const Color(0xFF1E3A8A),
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Row(children: [
              const Icon(Icons.local_parking_rounded, color: Colors.white, size: 40),
              const SizedBox(width: 12),
              const Expanded(
                child: Text('Lots P1 and P2 are gated. Reserve a spot and the barrier opens for your QR, '
                    'or send the reservation QR to a guest.',
                    style: TextStyle(color: Colors.white, height: 1.35)),
              ),
            ]),
          ),
        ),
        const SizedBox(height: 12),
        FilledButton.icon(onPressed: _reserve, icon: const Icon(Icons.add_rounded), label: const Text('Reserve a spot')),
        SectionTitle('Active reservations', trailing: Text('${live.length} / 2', style: const TextStyle(color: Color(0xFF667085)))),
        if (items == null)
          const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator()))
        else if (live.isEmpty)
          const EmptyState(Icons.local_parking_rounded, 'No parking reserved.\nReserve one for yourself or a guest.')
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
                  title: Text('${r['lot']} · ${r['spot']}${(r['guest_name'] as String).isEmpty ? '' : ' · ${r['guest_name']}'}'),
                  subtitle: Text('${whenLabel(r['start'])} · ${egp(r['price'] as num)}'),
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
                  Text(guest.isEmpty ? 'For ${r['user_name']}' : 'Guest: $guest',
                      style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
                  Text('${timeOf(fromEpoch(r['start']))}–${timeOf(fromEpoch(r['end']))} · ${remaining(r['end'])}',
                      style: const TextStyle(color: Color(0xFF667085))),
                  Text('${r['lot_name']} · ${egp(r['price'] as num)} billed to ${r['unit']}',
                      style: const TextStyle(color: Color(0xFF667085), fontSize: 12)),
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
  const _ReserveSheet();

  @override
  State<_ReserveSheet> createState() => _ReserveSheetState();
}

class _ReserveSheetState extends State<_ReserveSheet> {
  Map? _parking;
  String _lot = 'P1';
  double _startIn = 0;
  int _hours = 2;
  bool _guest = false;
  final _guestName = TextEditingController();
  final _plate = TextEditingController();
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    api.get('/api/parking').then((d) {
      if (mounted) setState(() => _parking = d as Map);
    }).catchError((_) {});
  }

  int get _rate => (_parking?['rate'] as num?)?.toInt() ?? 20;

  Future<void> _submit() async {
    if (_guest && _guestName.text.trim().isEmpty) {
      toast(context, 'Enter the guest\'s name', error: true);
      return;
    }
    setState(() => _busy = true);
    final res = await guard(context, () => api.post('/api/parking/reservations', {
          'lot': _lot,
          'hours': _hours,
          'start_in_hours': _startIn,
          if (_guest) 'guest_name': _guestName.text.trim(),
          if (_guest) 'plate': _plate.text.trim(),
        }));
    if (!mounted) return;
    setState(() => _busy = false);
    if (res != null) {
      sfx('success');
      toast(context, 'Spot ${res['spot']} reserved · ${egp(res['price'] as num)} added to your bill');
      Navigator.pop(context, Map<String, dynamic>.from(res as Map));
    }
  }

  @override
  Widget build(BuildContext context) {
    final lots = _parking == null ? <Map>[] : List<Map>.from(_parking!['lots'] as List);
    return SingleChildScrollView(
      padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(context).viewInsets.bottom + 20),
      child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        const Text('Reserve a parking spot', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
        Text('${egp(_rate)} per hour, billed to unit ${api.user!['unit']}', style: const TextStyle(color: Color(0xFF667085))),
        const SizedBox(height: 16),
        Row(children: [
          for (final (id, name) in const [('P1', 'By the clubhouse'), ('P2', 'By the market')]) ...[
            Expanded(
              child: _LotOption(
                id: id,
                name: name,
                free: lots.where((l) => l['id'] == id).map((l) => l['free'] as int).firstOrNull,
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
        const SizedBox(height: 8),
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          value: _guest,
          onChanged: (v) => setState(() => _guest = v),
          title: const Text('It\'s for a guest'),
          subtitle: const Text('Send them the reservation QR to open the barrier'),
        ),
        if (_guest) ...[
          TextField(controller: _guestName, decoration: const InputDecoration(labelText: 'Guest name')),
          const SizedBox(height: 10),
          TextField(controller: _plate, decoration: const InputDecoration(labelText: 'Car plate (optional)')),
          const SizedBox(height: 8),
        ],
        const SizedBox(height: 12),
        FilledButton(
          onPressed: _busy ? null : _submit,
          child: Text('Reserve in $_lot · $_hours h · ${egp(_hours * _rate)}'),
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

import 'dart:async';

import 'package:flutter/material.dart';

import '../../api.dart';
import '../../sfx.dart';
import '../../ui.dart';
import '../../widgets/qr_dialog.dart';

/// Visitor invitations, Uber/Careem rides and their gate QR codes.
class AccessTab extends StatefulWidget {
  const AccessTab({super.key, this.embedded = false});
  final bool embedded;

  @override
  State<AccessTab> createState() => _AccessTabState();
}

class _AccessTabState extends State<AccessTab> {
  List<Map<String, dynamic>> _passes = [];
  Map<String, dynamic>? _unit;
  bool _showHistory = false;
  Timer? _timer;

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
      final results = await Future.wait([api.get('/api/passes'), api.get('/api/unit')]);
      if (!mounted) return;
      setState(() {
        _passes = List<Map<String, dynamic>>.from(results[0] as List);
        _unit = Map<String, dynamic>.from(results[1] as Map);
      });
    } catch (_) {}
  }

  Future<void> _create(String type) async {
    final created = await showModalBottomSheet<Map<String, dynamic>>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => _CreatePassSheet(type: type),
    );
    if (created == null || !mounted) return;
    sfx('success');
    await _load();
    if (!mounted) return;
    _openQr(created);
  }

  void _openQr(Map<String, dynamic> p) {
    final isRide = p['type'] == 'ride';
    showQrDialog(context,
        title: isRide ? '${p['company']} ride' : p['name'] as String,
        subtitle: isRide
            ? 'Single-use pass${(p['plate'] as String).isNotEmpty ? ' · ${iso(p['plate'])}' : ''}'
            : 'Visitor pass for ${p['unit']} · send this QR to your guest',
        path: '/api/passes/${p['id']}/qr');
  }

  Future<void> _revoke(Map<String, dynamic> p) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        title: const Text('Revoke pass?'),
        content: Text('${p['name']} will no longer be able to enter.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(
              style: FilledButton.styleFrom(backgroundColor: danger),
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Revoke')),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    if (await guard(context, () => api.delete('/api/passes/${p['id']}')) != null) {
      sfx('tap');
      _load();
    }
  }

  @override
  Widget build(BuildContext context) {
    final active = _passes.where((p) => p['status'] == 'active').toList();
    final history = _passes.where((p) => p['status'] != 'active').toList();
    final shown = _showHistory ? history : active;
    final limit = (_unit?['invite_limit'] as num?)?.toInt() ?? 5;
    final used = (_unit?['active_invites'] as num?)?.toInt() ?? 0;
    final full = used >= limit;

    return SafeArea(
      top: !widget.embedded,
      child: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: EdgeInsets.fromLTRB(16, widget.embedded ? 4 : 12, 16, 24),
          children: [
            if (!widget.embedded) ...[
              const Text('Gate access', style: TextStyle(fontSize: 26, fontWeight: FontWeight.w800)),
              const SizedBox(height: 14),
            ],

            // Invite allowance
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    const Expanded(
                      child: Text('Visitor invites', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
                    ),
                    Text('$used / $limit active',
                        style: TextStyle(fontWeight: FontWeight.w700, color: full ? danger : brand)),
                  ]),
                  const SizedBox(height: 10),
                  ClipRRect(
                    borderRadius: BorderRadius.circular(6),
                    child: LinearProgressIndicator(
                      value: limit == 0 ? 0 : used / limit,
                      minHeight: 8,
                      color: full ? danger : brand,
                      backgroundColor: const Color(0xFFE4E7EC),
                    ),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    full
                        ? 'Limit reached. Revoke a pass or wait for one to expire.'
                        : 'Each unit can have up to $limit visitor passes active at once. Rides don\'t count.',
                    style: const TextStyle(fontSize: 12, color: Color(0xFF667085)),
                  ),
                ]),
              ),
            ),
            const SizedBox(height: 12),
            Row(children: [
              if (api.isOwner) ...[
                Expanded(
                  child: FilledButton.icon(
                    onPressed: full ? null : () => _create('visitor'),
                    icon: const Icon(Icons.person_add_alt_1_rounded),
                    label: const Text('Invite visitor'),
                  ),
                ),
                const SizedBox(width: 10),
              ],
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: () => _create('ride'),
                  icon: const Icon(Icons.local_taxi_rounded),
                  label: const Text('Uber / Careem'),
                ),
              ),
            ]),
            if (!api.isOwner)
              const Padding(
                padding: EdgeInsets.only(top: 8),
                child: Text('Only the unit owner can invite visitors.',
                    style: TextStyle(fontSize: 12, color: Color(0xFF667085))),
              ),

            SectionTitle(
              _showHistory ? 'Past passes' : 'Active passes',
              trailing: SegmentedButton<bool>(
                showSelectedIcon: false,
                style: const ButtonStyle(visualDensity: VisualDensity.compact),
                segments: const [
                  ButtonSegment(value: false, label: Text('Active')),
                  ButtonSegment(value: true, label: Text('History')),
                ],
                selected: {_showHistory},
                onSelectionChanged: (s) => setState(() => _showHistory = s.first),
              ),
            ),
            if (shown.isEmpty)
              EmptyState(Icons.qr_code_rounded, _showHistory ? 'No past passes' : 'No active passes.\nInvite a visitor or book a ride.')
            else
              for (final p in shown)
                Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Card(
                    child: ListTile(
                      contentPadding: const EdgeInsets.fromLTRB(14, 6, 6, 6),
                      leading: IconBadge(passIcon(p['type'] as String),
                          color: p['type'] == 'ride' ? const Color(0xFF0F172A) : brand),
                      title: Text(p['type'] == 'ride' ? '${p['company']} ride' : p['name'] as String,
                          style: const TextStyle(fontWeight: FontWeight.w600)),
                      subtitle: Text([
                        if ((p['plate'] as String).isNotEmpty) iso(p['plate']),
                        p['status'] == 'active' ? remaining(p['valid_to']) : 'until ${whenLabel(p['valid_to'])}',
                        if ((p['entries'] as num) > 0) '${p['entries']} entr${p['entries'] == 1 ? 'y' : 'ies'}',
                      ].join(' · ')),
                      trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                        StatusChip.forStatus(p['status'] as String),
                        if (p['status'] == 'active')
                          PopupMenuButton<String>(
                            onSelected: (v) => v == 'qr' ? _openQr(p) : _revoke(p),
                            itemBuilder: (_) => [
                              const PopupMenuItem(value: 'qr', child: Text('Show QR')),
                              if (api.isOwner || p['type'] == 'ride')
                                const PopupMenuItem(value: 'revoke', child: Text('Revoke')),
                            ],
                          ),
                      ]),
                      onTap: p['status'] == 'active' ? () => _openQr(p) : null,
                    ),
                  ),
                ),
          ],
        ),
      ),
    );
  }
}

class _CreatePassSheet extends StatefulWidget {
  const _CreatePassSheet({required this.type});
  final String type;

  @override
  State<_CreatePassSheet> createState() => _CreatePassSheetState();
}

class _CreatePassSheetState extends State<_CreatePassSheet> {
  final _name = TextEditingController();
  final _phone = TextEditingController();
  final _plate = TextEditingController();
  String _company = 'Uber';
  late double _hours = widget.type == 'ride' ? 1 : 24;
  bool _busy = false;

  bool get _ride => widget.type == 'ride';

  Future<void> _submit() async {
    setState(() => _busy = true);
    final res = await guard(context, () => api.post('/api/passes', {
          'type': widget.type,
          'name': _name.text.trim(),
          'phone': _phone.text.trim(),
          'plate': _plate.text.trim(),
          'company': _company,
          'hours': _hours,
        }));
    if (!mounted) return;
    setState(() => _busy = false);
    if (res != null) Navigator.pop(context, Map<String, dynamic>.from(res as Map));
  }

  @override
  Widget build(BuildContext context) {
    final durations = _ride
        ? const [(0.5, '30 min'), (1.0, '1 hour'), (2.0, '2 hours')]
        : const [(2.0, '2 hours'), (6.0, '6 hours'), (24.0, '1 day'), (72.0, '3 days')];
    return Padding(
      padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(context).viewInsets.bottom + 20),
      child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text(_ride ? 'Book a ride pass' : 'Invite a visitor',
            style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
        const SizedBox(height: 4),
        Text(
          _ride
              ? 'A single-use QR for your driver. It stops working after one entry.'
              : 'Your visitor gets a QR they can use for the whole visit.',
          style: const TextStyle(color: Color(0xFF667085)),
        ),
        const SizedBox(height: 16),
        if (_ride) ...[
          SegmentedButton<String>(
            segments: const [
              ButtonSegment(value: 'Uber', label: Text('Uber')),
              ButtonSegment(value: 'Careem', label: Text('Careem')),
            ],
            selected: {_company},
            onSelectionChanged: (s) => setState(() => _company = s.first),
          ),
          const SizedBox(height: 12),
          TextField(controller: _name, decoration: const InputDecoration(labelText: 'Driver name (optional)')),
        ] else ...[
          TextField(controller: _name, decoration: const InputDecoration(labelText: 'Visitor name')),
          const SizedBox(height: 12),
          TextField(
              controller: _phone,
              keyboardType: TextInputType.phone,
              decoration: const InputDecoration(labelText: 'Phone (optional)')),
        ],
        const SizedBox(height: 12),
        TextField(controller: _plate, decoration: const InputDecoration(labelText: 'Car plate (optional)')),
        const SizedBox(height: 16),
        const Text('Valid for', style: TextStyle(fontWeight: FontWeight.w600)),
        const SizedBox(height: 8),
        Wrap(spacing: 8, children: [
          for (final (h, label) in durations)
            ChoiceChip(label: Text(label), selected: _hours == h, onSelected: (_) => setState(() => _hours = h)),
        ]),
        const SizedBox(height: 20),
        FilledButton(onPressed: _busy ? null : _submit, child: Text(_ride ? 'Create ride pass' : 'Create invite')),
      ]),
    );
  }
}

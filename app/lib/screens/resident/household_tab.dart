import 'package:flutter/material.dart';

import '../../api.dart';
import '../../sfx.dart';
import '../../ui.dart';
import '../../widgets/qr_dialog.dart';

/// People registered to the unit. The owner adds and removes them; each gets a personal gate QR.
class HouseholdTab extends StatefulWidget {
  const HouseholdTab({super.key, this.embedded = false});

  /// Inside the Unit hub, which shows its own title.
  final bool embedded;

  @override
  State<HouseholdTab> createState() => _HouseholdTabState();
}

class _HouseholdTabState extends State<HouseholdTab> {
  Map<String, dynamic>? _unit;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final u = await guard(context, () => api.get('/api/unit'));
    if (u != null && mounted) setState(() => _unit = Map<String, dynamic>.from(u as Map));
  }

  Future<void> _add() async {
    final added = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => const _AddMemberSheet(),
    );
    if (added == true) _load();
  }

  Future<void> _remove(Map m) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        title: Text('Remove ${m['name']}?'),
        content: const Text('Their gate pass stops working immediately.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(
              style: FilledButton.styleFrom(backgroundColor: danger),
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Remove')),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    if (await guard(context, () => api.delete('/api/unit/members/${m['id']}')) != null) _load();
  }

  void _qr(Map m) => showQrDialog(context,
      title: m['name'] as String,
      subtitle: 'Personal gate pass · ${m['unit']}',
      path: '/api/qr/member/${m['id']}',
      rotating: true);

  @override
  Widget build(BuildContext context) {
    final members = _unit == null ? <Map>[] : List<Map>.from(_unit!['members'] as List);
    members.sort((a, b) => (a['role'] == 'owner' ? 0 : 1).compareTo(b['role'] == 'owner' ? 0 : 1));
    final me = api.user!['id'];

    final list = RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: EdgeInsets.fromLTRB(16, widget.embedded ? 4 : 12, 16, 24),
          children: [
            if (!widget.embedded) ...[
              const Text('Household', style: TextStyle(fontSize: 26, fontWeight: FontWeight.w800)),
              const SizedBox(height: 4),
            ],
            Text(
              api.isOwner
                  ? 'Register family and staff. Each person gets their own gate pass.'
                  : 'People registered to unit ${api.user!['unit']}.',
              style: const TextStyle(color: Color(0xFF667085)),
            ),
            const SizedBox(height: 12),
            if (api.isOwner)
              FilledButton.icon(
                onPressed: _add,
                icon: const Icon(Icons.person_add_rounded),
                label: const Text('Register a person'),
              ),
            SectionTitle('${members.length} people'),
            if (_unit == null)
              const Padding(padding: EdgeInsets.all(32), child: Center(child: CircularProgressIndicator()))
            else
              for (final m in members)
                Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Card(
                    child: ListTile(
                      contentPadding: const EdgeInsets.fromLTRB(14, 6, 6, 6),
                      leading: IconBadge(relationIcon(m['relation'] as String?),
                          color: m['role'] == 'owner' ? brand : const Color(0xFF6366F1)),
                      title: Text('${m['name']}${m['id'] == me ? ' (you)' : ''}',
                          style: const TextStyle(fontWeight: FontWeight.w600)),
                      subtitle: Text(_relationLabel(m['relation'] as String?)),
                      trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                        if (api.isOwner || m['id'] == me)
                          IconButton(tooltip: 'Gate pass', onPressed: () => _qr(m), icon: const Icon(Icons.qr_code_2_rounded)),
                        if (api.isOwner && m['role'] != 'owner')
                          IconButton(
                              tooltip: 'Remove',
                              onPressed: () => _remove(m),
                              icon: const Icon(Icons.person_remove_outlined, color: danger)),
                      ]),
                    ),
                  ),
                ),
          ],
        ),
      );
    return widget.embedded ? list : SafeArea(child: list);
  }

  static String _relationLabel(String? r) => switch (r) {
        'owner' => 'Owner',
        'driver' => 'Driver (staff)',
        'nanny' => 'Nanny (staff)',
        'housekeeper' => 'Housekeeper (staff)',
        _ => 'Family member',
      };
}

class _AddMemberSheet extends StatefulWidget {
  const _AddMemberSheet();

  @override
  State<_AddMemberSheet> createState() => _AddMemberSheetState();
}

class _AddMemberSheetState extends State<_AddMemberSheet> {
  final _name = TextEditingController();
  final _phone = TextEditingController();
  String _relation = 'family';
  bool _busy = false;

  Future<void> _submit() async {
    setState(() => _busy = true);
    final res = await guard(context,
        () => api.post('/api/unit/members', {'name': _name.text.trim(), 'phone': _phone.text.trim(), 'relation': _relation}));
    if (!mounted) return;
    setState(() => _busy = false);
    if (res != null) {
      sfx('success');
      toast(context, '${_name.text.trim()} registered to your unit');
      Navigator.pop(context, true);
    }
  }

  @override
  Widget build(BuildContext context) => Padding(
        padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(context).viewInsets.bottom + 20),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const Text('Register a person', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
          const SizedBox(height: 16),
          TextField(controller: _name, decoration: const InputDecoration(labelText: 'Full name')),
          const SizedBox(height: 12),
          TextField(
              controller: _phone,
              keyboardType: TextInputType.phone,
              decoration: const InputDecoration(labelText: 'Phone (optional)')),
          const SizedBox(height: 16),
          const Text('Relation', style: TextStyle(fontWeight: FontWeight.w600)),
          const SizedBox(height: 8),
          Wrap(spacing: 8, children: [
            for (final (v, label) in const [
              ('family', 'Family'),
              ('driver', 'Driver'),
              ('nanny', 'Nanny'),
              ('housekeeper', 'Housekeeper'),
            ])
              ChoiceChip(label: Text(label), selected: _relation == v, onSelected: (_) => setState(() => _relation = v)),
          ]),
          const SizedBox(height: 20),
          FilledButton(onPressed: _busy ? null : _submit, child: const Text('Register')),
        ]),
      );
}

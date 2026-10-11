import 'package:flutter/material.dart';

import '../../api.dart';
import '../../sfx.dart';
import '../../ui.dart';
import '../../widgets/qr_dialog.dart';

/// Court booking (padel, football) and clubhouse & gym memberships.
class ClubTab extends StatefulWidget {
  const ClubTab({super.key, required this.requests});

  /// Set by the 3D map: a facility id to open (a court's booking sheet, or 'clubhouse' for plans).
  final ValueNotifier<String?> requests;

  @override
  State<ClubTab> createState() => _ClubTabState();
}

class _ClubTabState extends State<ClubTab> {
  List<Map<String, dynamic>> _facilities = [];
  List<Map<String, dynamic>> _bookings = [];
  Map<String, dynamic>? _membership;               // the signed-in person's own coverage
  List<Map<String, dynamic>> _unitMemberships = [];
  bool _loaded = false;

  @override
  void initState() {
    super.initState();
    widget.requests.addListener(_onRequest);
    _load().then((_) => _onRequest());
  }

  @override
  void dispose() {
    widget.requests.removeListener(_onRequest);
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final r = await Future.wait([api.get('/api/facilities'), api.get('/api/bookings'), api.get('/api/memberships')]);
      if (!mounted) return;
      setState(() {
        _facilities = List<Map<String, dynamic>>.from(r[0] as List);
        _bookings = List<Map<String, dynamic>>.from(r[1] as List);
        final m = r[2] as Map;
        _membership = m['my_membership'] == null ? null : Map<String, dynamic>.from(m['my_membership'] as Map);
        _unitMemberships = List<Map<String, dynamic>>.from(m['memberships'] as List);
        _loaded = true;
      });
    } catch (_) {}
  }

  void _onRequest() {
    final id = widget.requests.value;
    if (id == null || !_loaded || !mounted) return;
    widget.requests.value = null;
    if (id == 'clubhouse') {
      _openPlans();
    } else {
      final fac = _facilities.where((f) => f['id'] == id).firstOrNull;
      if (fac != null) _openBooking(fac);
    }
  }

  Future<void> _openBooking(Map<String, dynamic> fac) async {
    final booked = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => _BookingSheet(facility: fac),
    );
    if (booked == true) _load();
  }

  Future<void> _openPlans() async {
    final joined = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => const _PlansSheet(),
    );
    if (joined == true) _load();
  }

  Future<void> _cancel(Map b) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        title: const Text('Cancel booking?'),
        content: Text('${b['facility_name']} · ${dayLabel(DateTime.parse(b['date'] as String))} · ${hourRange(b['hour'] as int)}'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Keep it')),
          FilledButton(
              style: FilledButton.styleFrom(backgroundColor: danger),
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Cancel booking')),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    if (await guard(context, () => api.delete('/api/bookings/${b['id']}')) != null) {
      sfx('tap');
      if (mounted) toast(context, 'Booking cancelled');
      _load();
    }
  }

  Future<void> _setAutoRenew(Map m, bool on) async {
    if (await guard(context, () => api.post('/api/memberships/${m['id']}/autorenew', {'on': on})) != null) _load();
  }

  @override
  Widget build(BuildContext context) {
    final upcoming = _bookings.where((b) => b['upcoming'] == true).toList();
    return SafeArea(
      child: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
          children: [
            const Text('Club & courts', style: TextStyle(fontSize: 26, fontWeight: FontWeight.w800)),
            const SizedBox(height: 14),
            if (!_loaded)
              const Padding(padding: EdgeInsets.all(40), child: Center(child: CircularProgressIndicator()))
            else ...[
              _MembershipCard(
                membership: _membership,
                onJoin: _openPlans,
                onAutoRenew: api.isOwner && _membership != null ? (v) => _setAutoRenew(_membership!, v) : null,
              ),
              const SectionTitle('Book a court'),
              for (final f in _facilities) _FacilityTile(facility: f, onTap: () => _openBooking(f)),
              SectionTitle('My bookings', trailing: Text('${upcoming.length} / 3', style: const TextStyle(color: Color(0xFF667085)))),
              if (upcoming.isEmpty)
                const EmptyState(Icons.sports_tennis_rounded, 'No upcoming bookings.\nEach unit can hold up to 3 at a time.')
              else
                for (final b in upcoming)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Card(
                      child: ListTile(
                        leading: IconBadge(b['facility_type'] == 'padel' ? Icons.sports_tennis_rounded : Icons.sports_soccer_rounded),
                        title: Text(b['facility_name'] as String, style: const TextStyle(fontWeight: FontWeight.w600)),
                        subtitle: Text('${dayLabel(DateTime.parse(b['date'] as String))} · ${hourRange(b['hour'] as int)} · ${egp(b['price'] as num)}'
                            '${b['user_name'] != api.user!['name'] ? '\nBooked by ${b['user_name']}' : ''}'),
                        isThreeLine: b['user_name'] != api.user!['name'],
                        trailing: IconButton(
                          tooltip: 'Cancel',
                          onPressed: () => _cancel(b),
                          icon: const Icon(Icons.event_busy_rounded, color: danger),
                        ),
                      ),
                    ),
                  ),
              if (api.isOwner && _unitMemberships.where((m) => m['status'] == 'active').length > 1) ...[
                const SectionTitle('Household memberships'),
                for (final m in _unitMemberships.where((m) => m['status'] == 'active'))
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Card(
                      child: ListTile(
                        leading: const IconBadge(Icons.fitness_center_rounded),
                        title: Text((m['plan_info'] as Map)['name'] as String, style: const TextStyle(fontWeight: FontWeight.w600)),
                        subtitle: Text('${(m['covered'] as List).map((u) => (u as Map)['name']).join(', ')}\n'
                            'Until ${dayLabel(fromEpoch(m['end']))} · ${m['auto_renew'] == true ? 'renews automatically' : 'ends then'}'),
                        isThreeLine: true,
                      ),
                    ),
                  ),
              ],
            ],
          ],
        ),
      ),
    );
  }
}

class _MembershipCard extends StatelessWidget {
  const _MembershipCard({required this.membership, required this.onJoin, this.onAutoRenew});
  final Map<String, dynamic>? membership;
  final VoidCallback onJoin;
  final ValueChanged<bool>? onAutoRenew;

  @override
  Widget build(BuildContext context) {
    final m = membership;
    if (m == null) {
      return Card(
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Row(children: [
              IconBadge(Icons.fitness_center_rounded, size: 44),
              SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('Clubhouse & gym', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
                  Text('Gym, lounge and pool club · members get 20% off courts', style: TextStyle(color: Color(0xFF667085))),
                ]),
              ),
            ]),
            const SizedBox(height: 14),
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                onPressed: onJoin,
                icon: const Icon(Icons.card_membership_rounded),
                label: Text(api.isOwner ? 'See membership plans' : 'See plans (the owner subscribes)'),
              ),
            ),
          ]),
        ),
      );
    }
    final plan = m['plan_info'] as Map;
    final covered = List<Map>.from(m['covered'] as List);
    return Container(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(20),
        gradient: const LinearGradient(colors: [Color(0xFF0F766E), Color(0xFF134E4A)], begin: Alignment.topLeft, end: Alignment.bottomRight),
      ),
      padding: const EdgeInsets.all(18),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          const Icon(Icons.verified_rounded, color: Color(0xFF99F6E4)),
          const SizedBox(width: 8),
          const Text('MEMBER', style: TextStyle(color: Color(0xFF99F6E4), fontWeight: FontWeight.w800, letterSpacing: 2)),
          const Spacer(),
          Text('Until ${dayLabel(fromEpoch(m['end']))}', style: const TextStyle(color: Colors.white70)),
        ]),
        const SizedBox(height: 10),
        Text(plan['name'] as String, style: const TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.w800)),
        const SizedBox(height: 4),
        Text(covered.map((u) => u['name']).join(' · '), style: const TextStyle(color: Colors.white70)),
        const SizedBox(height: 14),
        Row(children: [
          Expanded(
            child: FilledButton.icon(
              style: FilledButton.styleFrom(backgroundColor: Colors.white, foregroundColor: brand),
              onPressed: () => showQrDialog(context,
                  title: api.user!['name'] as String,
                  subtitle: 'Clubhouse check-in · same as your gate pass',
                  path: '/api/qr/member/${api.user!['id']}',
                  rotating: true),
              icon: const Icon(Icons.qr_code_2_rounded),
              label: const Text('Check-in pass'),
            ),
          ),
          if (onAutoRenew != null) ...[
            const SizedBox(width: 10),
            Column(children: [
              Switch(
                value: m['auto_renew'] == true,
                onChanged: onAutoRenew,
                activeThumbColor: Colors.white,
                activeTrackColor: const Color(0xFF14B8A6),
              ),
              const Text('Auto-renew', style: TextStyle(color: Colors.white70, fontSize: 11)),
            ]),
          ],
        ]),
      ]),
    );
  }
}

class _FacilityTile extends StatelessWidget {
  const _FacilityTile({required this.facility, required this.onTap});
  final Map<String, dynamic> facility;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final f = facility;
    final padel = f['type'] == 'padel';
    final member = f['is_member'] == true;
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Card(
        child: InkWell(
          borderRadius: BorderRadius.circular(16),
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Row(children: [
              IconBadge(padel ? Icons.sports_tennis_rounded : Icons.sports_soccer_rounded,
                  color: padel ? const Color(0xFF1D4ED8) : success, size: 48),
              const SizedBox(width: 14),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(f['name'] as String, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                  Text('${f['capacity']} · ${two(f['open'] as int)}:00–${two(f['close'] as int)}:00',
                      style: const TextStyle(fontSize: 13, color: Color(0xFF667085))),
                ]),
              ),
              Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
                Text(egp(member ? f['member_price'] as num : f['price'] as num),
                    style: const TextStyle(fontWeight: FontWeight.w800, color: brand)),
                Text(member ? 'member price /h' : 'per hour', style: const TextStyle(fontSize: 11, color: Color(0xFF667085))),
              ]),
              const SizedBox(width: 4),
              const Icon(Icons.chevron_right_rounded),
            ]),
          ),
        ),
      ),
    );
  }
}

// ------------------------------------------------------------------ booking

class _BookingSheet extends StatefulWidget {
  const _BookingSheet({required this.facility});
  final Map<String, dynamic> facility;

  @override
  State<_BookingSheet> createState() => _BookingSheetState();
}

class _BookingSheetState extends State<_BookingSheet> {
  final _days = List.generate(8, (i) => DateTime.now().add(Duration(days: i)));
  int _day = 0;
  List<Map<String, dynamic>>? _slots;
  int? _selected;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _loadSlots();
  }

  Future<void> _loadSlots() async {
    setState(() { _slots = null; _selected = null; });
    final res = await guard(context, () => api.get('/api/facilities/${widget.facility['id']}/slots?date=${isoDate(_days[_day])}'));
    if (res != null && mounted) setState(() => _slots = List<Map<String, dynamic>>.from(res['slots'] as List));
  }

  Future<void> _book() async {
    setState(() => _busy = true);
    final res = await guard(context, () => api.post('/api/bookings', {
          'facility': widget.facility['id'],
          'date': isoDate(_days[_day]),
          'hour': _selected,
        }));
    if (!mounted) return;
    setState(() => _busy = false);
    if (res != null) {
      sfx('success');
      toast(context, '${widget.facility['name']} booked · ${dayLabel(_days[_day])} ${hourRange(_selected!)}');
      Navigator.pop(context, true);
    } else {
      _loadSlots();      // someone may have taken it meanwhile
    }
  }

  @override
  Widget build(BuildContext context) {
    final f = widget.facility;
    final member = f['is_member'] == true;
    final price = member ? f['member_price'] as num : f['price'] as num;
    return SingleChildScrollView(
      padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(context).viewInsets.bottom + 20),
      child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text('Book ${f['name']}', style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
        Text('${f['location']} · ${f['capacity']}', style: const TextStyle(color: Color(0xFF667085))),
        const SizedBox(height: 14),
        SizedBox(
          height: 40,
          child: ListView.separated(
            scrollDirection: Axis.horizontal,
            itemCount: _days.length,
            separatorBuilder: (_, _) => const SizedBox(width: 8),
            itemBuilder: (_, i) => ChoiceChip(
              label: Text(dayLabel(_days[i])),
              selected: _day == i,
              onSelected: (_) { setState(() => _day = i); _loadSlots(); },
            ),
          ),
        ),
        const SizedBox(height: 14),
        if (_slots == null)
          const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator()))
        else
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final s in _slots!) _SlotChip(slot: s, selected: _selected == s['hour'], onTap: () => setState(() => _selected = s['hour'] as int)),
          ]),
        const SizedBox(height: 10),
        const Wrap(spacing: 14, children: [
          _Legend(color: Colors.white, border: true, text: 'Free'),
          _Legend(color: Color(0xFFE4E7EC), text: 'Booked'),
          _Legend(color: brand, text: 'Yours'),
        ]),
        const SizedBox(height: 16),
        FilledButton(
          onPressed: _selected == null || _busy ? null : _book,
          child: Text(_selected == null
              ? 'Pick a time'
              : 'Book ${dayLabel(_days[_day])} · ${hourRange(_selected!)} · ${egp(price)}${member ? ' (member)' : ''}'),
        ),
      ]),
    );
  }
}

class _SlotChip extends StatelessWidget {
  const _SlotChip({required this.slot, required this.selected, required this.onTap});
  final Map<String, dynamic> slot;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final status = slot['status'] as String;
    final free = status == 'free';
    final mine = status == 'mine';
    final bg = selected ? amber : mine ? brand : free ? Colors.white : const Color(0xFFE4E7EC);
    final fg = selected || mine ? Colors.white : free ? const Color(0xFF0F172A) : const Color(0xFF98A2B3);
    return InkWell(
      borderRadius: BorderRadius.circular(10),
      onTap: free ? onTap : null,
      child: Container(
        width: 72,
        padding: const EdgeInsets.symmetric(vertical: 10),
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.circular(10),
          border: Border.all(color: free && !selected ? const Color(0xFFD0D5DD) : Colors.transparent),
        ),
        child: Text('${two(slot['hour'] as int)}:00',
            textAlign: TextAlign.center,
            style: TextStyle(color: fg, fontWeight: FontWeight.w700,
                decoration: status == 'booked' || status == 'past' ? TextDecoration.lineThrough : null)),
      ),
    );
  }
}

class _Legend extends StatelessWidget {
  const _Legend({required this.color, required this.text, this.border = false});
  final Color color;
  final String text;
  final bool border;

  @override
  Widget build(BuildContext context) => Row(mainAxisSize: MainAxisSize.min, children: [
        Container(
          width: 14,
          height: 14,
          decoration: BoxDecoration(
            color: color,
            borderRadius: BorderRadius.circular(4),
            border: border ? Border.all(color: const Color(0xFFD0D5DD)) : null,
          ),
        ),
        const SizedBox(width: 5),
        Text(text, style: const TextStyle(fontSize: 12, color: Color(0xFF667085))),
      ]);
}

// ------------------------------------------------------------------ plans

class _PlansSheet extends StatefulWidget {
  const _PlansSheet();

  @override
  State<_PlansSheet> createState() => _PlansSheetState();
}

class _PlansSheetState extends State<_PlansSheet> {
  List<Map<String, dynamic>> _plans = [];
  List<Map<String, dynamic>> _members = [];
  String? _plan;
  String? _member;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    Future.wait([api.get('/api/memberships/plans'), api.get('/api/unit')]).then((r) {
      if (!mounted) return;
      setState(() {
        _plans = List<Map<String, dynamic>>.from(r[0] as List);
        _members = List<Map<String, dynamic>>.from((r[1] as Map)['members'] as List);
        _member = api.user!['id'] as String;
      });
    }).catchError((_) {});
  }

  Map<String, dynamic>? get _selectedPlan => _plans.where((p) => p['id'] == _plan).firstOrNull;

  Future<void> _subscribe() async {
    final plan = _selectedPlan!;
    final family = plan['scope'] == 'family';
    final who = family ? 'your family' : _members.firstWhere((m) => m['id'] == _member)['name'];
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        title: Text('Confirm ${plan['name']}'),
        content: Text('${egp(plan['price'] as num)} for ${plan['months'] == 12 ? '12 months' : '1 month'}, covering $who.\n\n'
            'Charged to unit ${api.user!['unit']}\'s compound account. Renews automatically; you can turn that off anytime.\n\n'
            'Demo: no real payment is taken.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Back')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Subscribe')),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    setState(() => _busy = true);
    final res = await guard(context, () => api.post('/api/memberships', {'plan': plan['id'], if (!family) 'member_id': _member}));
    if (!mounted) return;
    setState(() => _busy = false);
    if (res != null) {
      sfx('success');
      toast(context, 'Welcome to the club! Use your gate pass to check in.');
      Navigator.pop(context, true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final plan = _selectedPlan;
    return DraggableScrollableSheet(
      expand: false,
      initialChildSize: 0.85,
      maxChildSize: 0.95,
      builder: (_, scroll) => ListView(
        controller: scroll,
        padding: const EdgeInsets.fromLTRB(20, 0, 20, 24),
        children: [
          const Text('Clubhouse & gym plans', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
          const Text('Gym 6:00–24:00 · lounge · pool club · 20% off courts', style: TextStyle(color: Color(0xFF667085))),
          const SizedBox(height: 14),
          if (_plans.isEmpty) const Center(child: Padding(padding: EdgeInsets.all(24), child: CircularProgressIndicator())),
          for (final p in _plans)
            Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: InkWell(
                borderRadius: BorderRadius.circular(16),
                onTap: api.isOwner ? () => setState(() => _plan = p['id'] as String) : null,
                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 150),
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(color: _plan == p['id'] ? brand : const Color(0xFFE4E7EC), width: _plan == p['id'] ? 2 : 1),
                  ),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Row(children: [
                      Icon(p['scope'] == 'family' ? Icons.family_restroom_rounded : Icons.person_rounded, color: brand),
                      const SizedBox(width: 8),
                      Expanded(child: Text(p['name'] as String, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16))),
                      Text(egp(p['price'] as num), style: const TextStyle(fontWeight: FontWeight.w800, color: brand)),
                      Text(p['months'] == 12 ? ' /yr' : ' /mo', style: const TextStyle(color: Color(0xFF667085))),
                    ]),
                    const SizedBox(height: 6),
                    for (final perk in p['perks'] as List)
                      Padding(
                        padding: const EdgeInsets.only(top: 3),
                        child: Row(children: [
                          const Icon(Icons.check_rounded, size: 16, color: success),
                          const SizedBox(width: 6),
                          Expanded(child: Text(perk as String, style: const TextStyle(fontSize: 13))),
                        ]),
                      ),
                  ]),
                ),
              ),
            ),
          if (plan != null && plan['scope'] == 'individual') ...[
            const SizedBox(height: 6),
            const Text('Who is it for?', style: TextStyle(fontWeight: FontWeight.w600)),
            const SizedBox(height: 8),
            Wrap(spacing: 8, runSpacing: 8, children: [
              for (final m in _members)
                ChoiceChip(label: Text(m['name'] as String), selected: _member == m['id'], onSelected: (_) => setState(() => _member = m['id'] as String)),
            ]),
          ],
          const SizedBox(height: 16),
          if (!api.isOwner)
            const Text('Only the unit owner can subscribe.', textAlign: TextAlign.center, style: TextStyle(color: Color(0xFF667085)))
          else
            FilledButton(
              onPressed: plan == null || _busy ? null : _subscribe,
              child: Text(plan == null ? 'Choose a plan' : 'Continue · ${egp(plan['price'] as num)}'),
            ),
        ],
      ),
    );
  }
}

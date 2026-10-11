import 'package:flutter/material.dart';

import '../api.dart';
import '../ui.dart';
import '../widgets/community.dart';
import '../widgets/compound_map.dart';
import '../widgets/gate_car_sheet.dart';
import '../widgets/gate_log.dart';
import '../widgets/live_cards.dart';
import 'admin_facilities.dart';
import 'admin_more.dart';
import 'admin_services.dart';

/// Compound management dashboard.
class AdminShell extends StatefulWidget {
  const AdminShell({super.key, required this.onSignOut});
  final VoidCallback onSignOut;

  @override
  State<AdminShell> createState() => _AdminShellState();
}

class _AdminShellState extends State<AdminShell> {
  int _tab = 0;

  @override
  Widget build(BuildContext context) {
    final wide = MediaQuery.of(context).size.width >= 900;
    const destinations = [
      (Icons.dashboard_rounded, 'Overview'),
      (Icons.insights_rounded, 'Analytics'),
      (Icons.warning_amber_rounded, 'Safety'),
      (Icons.campaign_rounded, 'Notices'),
      (Icons.apartment_rounded, 'Units'),
      (Icons.sports_tennis_rounded, 'Facilities'),
      (Icons.build_rounded, 'Maintenance'),
      (Icons.receipt_long_rounded, 'Billing'),
      (Icons.history_rounded, 'Gate log'),
      (Icons.tune_rounded, 'Settings'),
    ];
    final pages = [
      _Overview(active: _tab == 0),
      const AdminAnalytics(),
      const AdminSafety(),
      const AdminNotices(),
      const _Units(),
      const AdminFacilities(),
      const AdminMaintenance(),
      const AdminBilling(),
      const _Log(),
      const _Settings(),
    ];
    final title = Row(children: [
      Container(
        width: 32,
        height: 32,
        decoration: BoxDecoration(color: brand, borderRadius: BorderRadius.circular(9)),
        child: const Icon(Icons.apartment_rounded, color: Colors.white, size: 20),
      ),
      const SizedBox(width: 10),
      const Text('Smart Compound · Management'),
    ]);
    final signOut = Row(mainAxisSize: MainAxisSize.min, children: [
      const SoundToggle(),
      IconButton(tooltip: 'Switch account', onPressed: widget.onSignOut, icon: const Icon(Icons.logout_rounded)),
    ]);

    if (!wide) {
      // Ten sections don't fit a bottom bar on a phone: use a side menu instead.
      return Scaffold(
        appBar: AppBar(title: Text(destinations[_tab].$2), actions: [signOut]),
        drawer: NavigationDrawer(
          selectedIndex: _tab,
          onDestinationSelected: (i) {
            setState(() => _tab = i);
            Navigator.pop(context);
          },
          children: [
            Padding(padding: const EdgeInsets.fromLTRB(20, 20, 16, 12), child: title),
            for (final (i, l) in destinations) NavigationDrawerDestination(icon: Icon(i), label: Text(l)),
          ],
        ),
        body: IndexedStack(index: _tab, children: pages),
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
        Expanded(child: IndexedStack(index: _tab, children: pages)),
      ]),
    );
  }
}

class _Overview extends StatelessWidget {
  const _Overview({required this.active});
  final bool active;

  @override
  Widget build(BuildContext context) {
    final wide = MediaQuery.of(context).size.width >= 1200;
    final map = Card(
      clipBehavior: Clip.antiAlias,
      child: SizedBox(
        height: wide ? 480 : 340,
        child: CompoundMap(active: active, onCarTap: (car) => showGateCarSheet(context, car)),
      ),
    );
    final log = const Card(clipBehavior: Clip.antiAlias, child: GateLog(limit: 7, shrinkWrap: true));

    return ListView(padding: const EdgeInsets.all(20), children: [
      const AlertBanner(),
      Poller(
        path: '/api/admin/overview',
        every: const Duration(seconds: 3),
        builder: (_, d) {
          String v(String k) => d == null ? '—' : '${d[k]}';
          return Wrap(spacing: 12, runSpacing: 12, children: [
            for (final (icon, label, value, caption, color) in [
              (Icons.apartment_rounded, 'Units', '${v('occupied_units')} / ${v('units')}', 'with registered residents', brand),
              (Icons.groups_rounded, 'Residents', v('residents'), 'owners and household', const Color(0xFF6366F1)),
              (Icons.qr_code_2_rounded, 'Active passes', v('active_passes'), 'visitors and rides', const Color(0xFF0284C7)),
              (Icons.login_rounded, 'Entries (24h)', v('entries_24h'), '${v('denied_24h')} denied', success),
              (Icons.delivery_dining_rounded, 'Pending deliveries', v('pending_deliveries'), 'awaiting residents', amber),
              (Icons.build_rounded, 'Open repairs', v('open_requests'), 'maintenance requests', const Color(0xFFEA580C)),
              (Icons.account_balance_wallet_rounded, 'Outstanding', d == null ? '—' : egp(d['outstanding'] as num), 'owed by units',
                  const Color(0xFF7C3AED)),
            ])
              SizedBox(width: 210, child: StatCard(icon: icon, label: label, value: value, caption: caption, color: color)),
            const SizedBox(width: 210, child: ParkingCard()),
          ]);
        },
      ),
      const SectionTitle('Compound'),
      if (wide)
        Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Expanded(flex: 3, child: map),
          const SizedBox(width: 16),
          Expanded(flex: 2, child: log),
        ])
      else ...[
        map,
        const SectionTitle('Latest at the gate'),
        log,
      ],
      const SectionTitle('Environmental monitoring'),
      const EnvPanel(),
    ]);
  }
}

class _Units extends StatelessWidget {
  const _Units();

  @override
  Widget build(BuildContext context) => Poller(
        path: '/api/admin/units',
        every: const Duration(seconds: 5),
        builder: (_, data) {
          if (data == null) return const Center(child: CircularProgressIndicator());
          final units = List<Map>.from(data as List);
          final occupied = units.where((u) => (u['members'] as List).isNotEmpty).toList();
          return ListView(padding: const EdgeInsets.all(20), children: [
            Text('${occupied.length} occupied of ${units.length} units',
                style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
            const SizedBox(height: 12),
            Card(
              clipBehavior: Clip.antiAlias,
              child: SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: DataTable(
                  headingTextStyle: const TextStyle(fontWeight: FontWeight.w700, color: Color(0xFF344054)),
                  columns: const [
                    DataColumn(label: Text('Unit')),
                    DataColumn(label: Text('Type')),
                    DataColumn(label: Text('Owner')),
                    DataColumn(label: Text('Household')),
                    DataColumn(label: Text('Active invites')),
                  ],
                  rows: [
                    for (final u in occupied)
                      DataRow(cells: [
                        DataCell(Text(u['code'] as String, style: const TextStyle(fontWeight: FontWeight.w600))),
                        DataCell(Text(u['type'] as String)),
                        DataCell(Text((u['members'] as List)
                            .cast<Map>()
                            .firstWhere((m) => m['role'] == 'owner', orElse: () => {'name': '—'})['name'] as String)),
                        DataCell(Text('${(u['members'] as List).length} people')),
                        DataCell(Text('${u['active_invites']}')),
                      ]),
                  ],
                ),
              ),
            ),
          ]);
        },
      );
}

class _Log extends StatelessWidget {
  const _Log();

  @override
  Widget build(BuildContext context) => const Padding(
        padding: EdgeInsets.all(20),
        child: Card(clipBehavior: Clip.antiAlias, child: GateLog()),
      );
}

class _Settings extends StatefulWidget {
  const _Settings();

  @override
  State<_Settings> createState() => _SettingsState();
}

class _SettingsState extends State<_Settings> {
  int? _limit;

  @override
  void initState() {
    super.initState();
    api.get('/api/admin/overview').then((d) {
      if (mounted) setState(() => _limit = (d['invite_limit'] as num).toInt());
    }).catchError((_) {});
  }

  Future<void> _save(int limit) async {
    final res = await guard(context, () => api.put('/api/admin/settings', {'invite_limit': limit}));
    if (res != null && mounted) {
      setState(() => _limit = limit);
      toast(context, 'Invite limit set to $limit active passes per unit');
    }
  }

  Future<void> _reset() async {
    final res = await guard(context, () => api.post('/api/demo/reset'));
    if (res != null && mounted) toast(context, 'Demo data restored');
  }

  @override
  Widget build(BuildContext context) => ListView(padding: const EdgeInsets.all(20), children: [
        PhoneWidth(
          maxWidth: 640,
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Row(children: [
                  const IconBadge(Icons.person_add_alt_1_rounded),
                  const SizedBox(width: 14),
                  const Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text('Visitor invite limit', style: TextStyle(fontWeight: FontWeight.w700)),
                      Text('Maximum active visitor passes per unit', style: TextStyle(color: Color(0xFF667085))),
                    ]),
                  ),
                  IconButton(
                    onPressed: _limit == null || _limit! <= 1 ? null : () => _save(_limit! - 1),
                    icon: const Icon(Icons.remove_circle_outline),
                  ),
                  Text(_limit?.toString() ?? '—', style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
                  IconButton(
                    onPressed: _limit == null ? null : () => _save(_limit! + 1),
                    icon: const Icon(Icons.add_circle_outline),
                  ),
                ]),
              ),
            ),
            const SizedBox(height: 12),
            Card(
              child: ListTile(
                leading: const IconBadge(Icons.restart_alt_rounded, color: danger),
                title: const Text('Reset demo data', style: TextStyle(fontWeight: FontWeight.w700)),
                subtitle: const Text('Restores the seed residents, passes and gate log'),
                trailing: OutlinedButton(onPressed: _reset, child: const Text('Reset')),
              ),
            ),
          ]),
        ),
      ]);
}

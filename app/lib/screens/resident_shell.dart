import 'dart:async';

import 'package:flutter/material.dart';

import '../api.dart';
import '../deliveries.dart';
import '../sfx.dart';
import '../ui.dart';
import '../widgets/community.dart';
import 'resident/access_hub.dart';
import 'resident/club_tab.dart';
import 'resident/home_tab.dart';
import 'resident/my_home_tab.dart';
import 'resident/unit_hub.dart';

class ResidentShell extends StatefulWidget {
  const ResidentShell({super.key, required this.onSignOut});
  final VoidCallback onSignOut;

  @override
  State<ResidentShell> createState() => _ResidentShellState();
}

class _ResidentShellState extends State<ResidentShell> {
  int _tab = 0;
  final Set<String> _prompted = {};
  Timer? _deliveryTimer;
  int _pending = 0;
  final _clubRequests = ValueNotifier<String?>(null);
  final _accessSection = ValueNotifier<int>(0);
  final _unitSection = ValueNotifier<int>(0);

  @override
  void initState() {
    super.initState();
    _poll();
    _deliveryTimer = Timer.periodic(const Duration(seconds: 3), (_) => _poll());
  }

  void _poll() {
    _checkDeliveries();
    _checkNotifications();
    _checkAlerts();
  }

  // ---------------------------------------------------------------- notifications
  double? _notifSince;     // server clock; the first poll only syncs it, so old items aren't replayed

  Future<void> _checkNotifications() async {
    try {
      final q = _notifSince == null ? '' : '?since=$_notifSince';
      final res = await api.get('/api/notifications$q') as Map;
      if (!mounted) return;
      _notifSince = (res['now'] as num).toDouble();
      for (final n in res['items'] as List) {
        final announcement = n['kind'] == 'announcement';
        sfx(announcement ? 'chime' : 'notify');
        final icon = switch (n['kind']) {
          'announcement' => Icons.campaign_rounded,
          'maintenance' => Icons.build_rounded,
          _ => Icons.directions_walk_rounded,
        };
        _showNotice(icon, announcement ? 'Announcement: ${n['title']}' : n['title'] as String, n['body'] as String);
      }
    } catch (_) {}
  }

  void _showNotice(IconData icon, String title, String body) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      behavior: SnackBarBehavior.floating,
      duration: const Duration(seconds: 6),
      backgroundColor: const Color(0xFF0F172A),
      content: Row(children: [
        Icon(icon, color: const Color(0xFF5EEAD4)),
        const SizedBox(width: 12),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
            Text(title, style: const TextStyle(fontWeight: FontWeight.w700)),
            if (body.isNotEmpty) Text(body, maxLines: 2, overflow: TextOverflow.ellipsis, style: const TextStyle(color: Colors.white70)),
          ]),
        ),
      ]),
    ));
  }

  // ---------------------------------------------------------------- emergency alerts
  final Set<String> _alarmShown = {};
  bool _alarmOpen = false;

  Future<void> _checkAlerts() async {
    if (_alarmOpen) return;
    try {
      final alerts = List<Map>.from(await api.get('/api/alerts/active') as List);
      if (!mounted) return;
      for (final a in alerts) {
        // Each alert pops up once; after "Hide for now" the red banner on Home reopens it.
        if (a['me_safe'] != true && _alarmShown.add(a['id'] as String)) {
          await _openAlarm(a);
          break;
        }
      }
    } catch (_) {}
  }

  Future<void> _openAlarm(Map a) async {
    _alarmOpen = true;
    await showEmergency(context, a);
    _alarmOpen = false;
  }

  @override
  void dispose() {
    _deliveryTimer?.cancel();
    _clubRequests.dispose();
    _accessSection.dispose();
    _unitSection.dispose();
    super.dispose();
  }

  /// Simulates a push notification: a courier registered at the gate pops up here.
  Future<void> _checkDeliveries() async {
    try {
      final list = List<Map<String, dynamic>>.from(await api.get('/api/deliveries') as List);
      if (!mounted) return;
      // Answered elsewhere (another household member) while our popup is open: close it.
      final open = _dialogFor;
      if (open != null && list.any((d) => d['id'] == open && d['status'] != 'pending')) _closeDialog();
      final pending = list.where(Deliveries.isPending).toList();
      setState(() => _pending = pending.length);
      for (final d in pending) {
        if (_dialogFor == null && _prompted.add(d['id'] as String)) await _promptDelivery(d);
      }
    } catch (_) {}
  }

  String? _dialogFor;
  BuildContext? _dialogContext;

  void _closeDialog() {
    final ctx = _dialogContext;
    _dialogFor = null;
    _dialogContext = null;
    if (ctx != null && ctx.mounted) Navigator.pop(ctx);
  }

  Future<void> _promptDelivery(Map<String, dynamic> d) async {
    sfx('notify');
    _dialogFor = d['id'] as String;
    final approve = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (dialogContext) {
        _dialogContext = dialogContext;
        return AlertDialog(
        icon: const IconBadge(Icons.delivery_dining_rounded, color: amber, size: 52),
        title: Text('${d['company']} delivery at the gate'),
        content: Text(
          [
            if ((d['courier'] as String).isNotEmpty) 'Courier: ${d['courier']}',
            if ((d['note'] as String).isNotEmpty) d['note'],
            'Let them in to unit ${d['unit']}?',
          ].join('\n'),
          textAlign: TextAlign.center,
        ),
        actionsAlignment: MainAxisAlignment.center,
        actions: [
          OutlinedButton(onPressed: () => Navigator.pop(dialogContext, false), child: const Text('Reject')),
          FilledButton(onPressed: () => Navigator.pop(dialogContext, true), child: const Text('Let them in')),
        ],
      );
      },
    );
    _dialogFor = null;
    _dialogContext = null;
    if (approve == null || !mounted) return;
    _accessSection.value = 1;                        // show the list, which reflects the answer instantly
    await Deliveries.respond(context, d, approve);
    if (mounted) _checkDeliveries();
  }

  /// Switch tab, optionally to a section inside it (Access: passes/deliveries/parking,
  /// Unit: people/bills/repairs).
  void _go(int i, [int? section]) {
    if (section != null) (i == 1 ? _accessSection : _unitSection).value = section;
    setState(() => _tab = i);
  }

  /// From the 3D map: open a court's booking sheet, or the plans for the clubhouse.
  void _openFacility(String id) {
    _clubRequests.value = id;
    _go(2);
  }

  @override
  Widget build(BuildContext context) {
    final tabs = [
      HomeTab(onNavigate: _go, onOpenFacility: _openFacility, onSignOut: widget.onSignOut, active: _tab == 0, onOpenAlert: _openAlarm),
      AccessHub(pendingDeliveries: _pending, section: _accessSection),
      ClubTab(requests: _clubRequests),
      MyHomeTab(active: _tab == 3),
      UnitHub(section: _unitSection, active: _tab == 4),
    ];
    return Scaffold(
      body: PhoneWidth(child: IndexedStack(index: _tab, children: tabs)),
      bottomNavigationBar: PhoneWidth(
        shrinkHeight: true,
        child: NavigationBar(
          selectedIndex: _tab,
          onDestinationSelected: _go,
          labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
          destinations: [
            const NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home_rounded), label: 'Home'),
            NavigationDestination(
              icon: Badge(isLabelVisible: _pending > 0, label: Text('$_pending'), child: const Icon(Icons.qr_code_2_rounded)),
              label: 'Access',
            ),
            const NavigationDestination(
                icon: Icon(Icons.sports_tennis_outlined), selectedIcon: Icon(Icons.sports_tennis_rounded), label: 'Club'),
            const NavigationDestination(icon: Icon(Icons.view_in_ar_outlined), selectedIcon: Icon(Icons.view_in_ar_rounded), label: 'My Home'),
            const NavigationDestination(icon: Icon(Icons.apartment_outlined), selectedIcon: Icon(Icons.apartment_rounded), label: 'Unit'),
          ],
        ),
      ),
    );
  }
}

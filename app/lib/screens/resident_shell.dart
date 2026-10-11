import 'dart:async';

import 'package:flutter/material.dart';

import '../api.dart';
import '../sfx.dart';
import '../ui.dart';
import 'resident/access_hub.dart';
import 'resident/club_tab.dart';
import 'resident/home_tab.dart';
import 'resident/household_tab.dart';
import 'resident/my_home_tab.dart';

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

  @override
  void initState() {
    super.initState();
    _checkDeliveries();
    _deliveryTimer = Timer.periodic(const Duration(seconds: 3), (_) => _checkDeliveries());
  }

  @override
  void dispose() {
    _deliveryTimer?.cancel();
    _clubRequests.dispose();
    _accessSection.dispose();
    super.dispose();
  }

  /// Simulates a push notification: a courier registered at the gate pops up here.
  Future<void> _checkDeliveries() async {
    try {
      final list = List<Map<String, dynamic>>.from(await api.get('/api/deliveries') as List);
      final pending = list.where((d) => d['status'] == 'pending').toList();
      if (!mounted) return;
      setState(() => _pending = pending.length);
      for (final d in pending) {
        if (_prompted.add(d['id'] as String)) await _promptDelivery(d);
      }
    } catch (_) {}
  }

  Future<void> _promptDelivery(Map<String, dynamic> d) async {
    sfx('notify');
    final approve = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (_) => AlertDialog(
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
          OutlinedButton(onPressed: () => Navigator.pop(context, false), child: const Text('Reject')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Let them in')),
        ],
      ),
    );
    if (approve == null || !mounted) return;
    final res = await guard(context, () => api.post('/api/deliveries/${d['id']}/respond', {'approve': approve}));
    if (res != null && mounted) {
      _accessSection.value = 1;
      sfx(approve ? 'granted' : 'tap');
      toast(context, approve ? 'Gate opened for the courier' : 'Delivery rejected');
      _checkDeliveries();
    }
  }

  void _go(int i) => setState(() => _tab = i);

  /// From the 3D map: open a court's booking sheet, or the plans for the clubhouse.
  void _openFacility(String id) {
    _clubRequests.value = id;
    _go(2);
  }

  @override
  Widget build(BuildContext context) {
    final tabs = [
      HomeTab(onNavigate: _go, onOpenFacility: _openFacility, onSignOut: widget.onSignOut, active: _tab == 0),
      AccessHub(pendingDeliveries: _pending, section: _accessSection),
      ClubTab(requests: _clubRequests),
      MyHomeTab(active: _tab == 3),
      const HouseholdTab(),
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
            const NavigationDestination(icon: Icon(Icons.groups_outlined), selectedIcon: Icon(Icons.groups_rounded), label: 'Household'),
          ],
        ),
      ),
    );
  }
}

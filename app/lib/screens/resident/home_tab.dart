import 'package:flutter/material.dart';

import '../../api.dart';
import '../../ui.dart';
import '../../widgets/community.dart';
import '../../widgets/compound_map.dart';
import '../../widgets/live_cards.dart';
import '../../widgets/qr_dialog.dart';

class HomeTab extends StatelessWidget {
  const HomeTab({super.key, required this.onNavigate, required this.onOpenFacility, required this.onSignOut, this.active = true, this.onOpenAlert});
  final void Function(int tab) onNavigate;
  final void Function(String facility) onOpenFacility;
  final VoidCallback onSignOut;
  final bool active;
  final Future<void> Function(Map alert)? onOpenAlert;

  @override
  Widget build(BuildContext context) {
    final user = api.user!;
    final unit = user['unit'] as String;
    final parts = unit.split('-');
    final first = (user['name'] as String).split(' ').first;

    return SafeArea(
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
        children: [
          Row(children: [
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('Hi $first', style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w800)),
                Text(parts[0] == 'V' ? 'Villa $unit · Phase 2' : 'Unit $unit · Building ${parts[0]}, floor ${parts[1][0]}',
                    style: const TextStyle(color: Color(0xFF667085))),
              ]),
            ),
            const SoundToggle(),
            IconButton.filledTonal(
              tooltip: 'Switch account',
              onPressed: onSignOut,
              icon: const Icon(Icons.logout_rounded),
            ),
          ]),
          const SizedBox(height: 16),
          const StorageWarning(),
          AlertBanner(onOpen: onOpenAlert),

          // Personal gate pass
          Card(
            color: brand,
            child: InkWell(
              borderRadius: BorderRadius.circular(16),
              onTap: () => showQrDialog(context,
                  title: user['name'] as String,
                  subtitle: 'Personal gate pass · $unit',
                  path: '/api/qr/member/${user['id']}',
                  rotating: true),
              child: const Padding(
                padding: EdgeInsets.all(18),
                child: Row(children: [
                  Icon(Icons.qr_code_2_rounded, color: Colors.white, size: 44),
                  SizedBox(width: 14),
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text('My gate pass',
                          style: TextStyle(color: Colors.white, fontSize: 18, fontWeight: FontWeight.w700)),
                      Text('Show this at the gate to enter', style: TextStyle(color: Color(0xFFCCEDE9))),
                    ]),
                  ),
                  Icon(Icons.chevron_right_rounded, color: Colors.white),
                ]),
              ),
            ),
          ),
          const SizedBox(height: 12),

          // Quick actions
          Row(children: [
            if (api.isOwner) _Quick(Icons.person_add_alt_1_rounded, 'Invite\nvisitor', () => onNavigate(1)),
            _Quick(Icons.local_taxi_rounded, 'Uber /\nCareem', () => onNavigate(1)),
            _Quick(Icons.lightbulb_outline_rounded, 'Control\nmy home', () => onNavigate(3)),
            _Quick(Icons.sports_tennis_rounded, 'Book a\ncourt', () => onNavigate(2)),
          ]),

          const SectionTitle('Compound'),
          ClipRRect(
            borderRadius: BorderRadius.circular(16),
            child: SizedBox(
              height: 340,
              child: CompoundMap(unit: unit, active: active, onOpenUnit: (_) => onNavigate(3), onOpenFacility: onOpenFacility),
            ),
          ),
          const Padding(
            padding: EdgeInsets.fromLTRB(4, 8, 4, 0),
            child: Text('Tap your highlighted unit to step inside, or a court to book it.',
                style: TextStyle(fontSize: 12, color: Color(0xFF667085))),
          ),
          const SizedBox(height: 12),
          const Row(children: [
            Expanded(child: ParkingCard()),
            SizedBox(width: 12),
            Expanded(child: EnvCard()),
          ]),
          const AnnouncementsList(),
        ],
      ),
    );
  }
}

class _Quick extends StatelessWidget {
  const _Quick(this.icon, this.label, this.onTap);
  final IconData icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Expanded(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 4),
          child: Card(
            child: InkWell(
              borderRadius: BorderRadius.circular(16),
              onTap: onTap,
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 4),
                child: Column(children: [
                  IconBadge(icon, size: 36),
                  const SizedBox(height: 8),
                  Text(label, textAlign: TextAlign.center, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                ]),
              ),
            ),
          ),
        ),
      );
}

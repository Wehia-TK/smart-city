import 'package:flutter/material.dart';

import '../../api.dart';
import '../../ui.dart';
import '../../widgets/community.dart';
import '../../widgets/compound_map.dart';
import '../../widgets/live_cards.dart';
import '../../widgets/qr_dialog.dart';

class HomeTab extends StatelessWidget {
  const HomeTab({super.key, required this.onNavigate, required this.onOpenFacility, required this.onSignOut, this.active = true, this.onOpenAlert});
  final void Function(int tab, [int? section]) onNavigate;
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
            _Quick(Icons.local_parking_rounded, 'Reserve\nparking', () => onNavigate(1, 2)),
            _Quick(Icons.sports_tennis_rounded, 'Book a\ncourt', () => onNavigate(2)),
          ]),
          const SizedBox(height: 4),
          _AccountStrip(onBills: () => onNavigate(4, 1), onRepairs: () => onNavigate(4, 2)),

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

/// Balance due and open repair requests, one tap from each.
class _AccountStrip extends StatelessWidget {
  const _AccountStrip({required this.onBills, required this.onRepairs});
  final VoidCallback onBills, onRepairs;

  @override
  Widget build(BuildContext context) => Row(children: [
        Expanded(
          child: Poller(
            path: '/api/billing',
            every: const Duration(seconds: 8),
            builder: (_, d) => _StripCard(
              icon: Icons.receipt_long_rounded,
              color: const Color(0xFF0F172A),
              title: d == null ? 'Bill' : egp(d['balance'] as num),
              caption: d == null ? '' : (d['balance'] as num) > 0 ? 'Balance due' : 'All paid up',
              onTap: onBills,
            ),
          ),
        ),
        Expanded(
          child: Poller(
            path: '/api/maintenance',
            every: const Duration(seconds: 8),
            builder: (_, d) {
              final open = d == null ? 0 : (d as List).where((m) => !['done', 'cancelled'].contains(m['status'])).length;
              return _StripCard(
                icon: Icons.build_rounded,
                color: const Color(0xFFEA580C),
                title: open == 0 ? 'Repairs' : '$open open',
                caption: open == 0 ? 'Report a problem' : 'Track your requests',
                onTap: onRepairs,
              );
            },
          ),
        ),
      ]);
}

class _StripCard extends StatelessWidget {
  const _StripCard({required this.icon, required this.color, required this.title, required this.caption, required this.onTap});
  final IconData icon;
  final Color color;
  final String title, caption;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(horizontal: 4),
        child: Card(
          child: InkWell(
            borderRadius: BorderRadius.circular(16),
            onTap: onTap,
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Row(children: [
                IconBadge(icon, color: color, size: 36),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(title, maxLines: 1, overflow: TextOverflow.ellipsis,
                        style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 15)),
                    Text(caption, maxLines: 1, overflow: TextOverflow.ellipsis,
                        style: const TextStyle(fontSize: 12, color: Color(0xFF667085))),
                  ]),
                ),
              ]),
            ),
          ),
        ),
      );
}

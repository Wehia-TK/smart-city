import 'package:flutter/material.dart';

import '../../api.dart';
import 'bills_tab.dart';
import 'household_tab.dart';
import 'maintenance_tab.dart';

/// Everything about the unit itself: who lives there, its bill, and repair requests.
class UnitHub extends StatefulWidget {
  const UnitHub({super.key, required this.section, required this.active});

  /// 0 = people, 1 = bills, 2 = repairs. Lets other screens jump straight to a section.
  final ValueNotifier<int> section;
  final bool active;

  @override
  State<UnitHub> createState() => _UnitHubState();
}

class _UnitHubState extends State<UnitHub> {
  final _bills = GlobalKey<BillsTabState>();
  final _repairs = GlobalKey<MaintenanceTabState>();

  @override
  void initState() {
    super.initState();
    widget.section.addListener(_refresh);
  }

  @override
  void dispose() {
    widget.section.removeListener(_refresh);
    super.dispose();
  }

  @override
  void didUpdateWidget(UnitHub old) {
    super.didUpdateWidget(old);
    if (widget.active && !old.active) _refresh();
  }

  // Charges and request updates happen on other screens and on the server: refresh on show.
  void _refresh() {
    _bills.currentState?.load();
    _repairs.currentState?.load();
  }

  @override
  Widget build(BuildContext context) => SafeArea(
        bottom: false,
        child: ValueListenableBuilder<int>(
          valueListenable: widget.section,
          builder: (_, section, _) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('Unit ${api.user!['unit']}', style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w800)),
                const SizedBox(height: 8),
                SizedBox(
                  width: double.infinity,
                  child: SegmentedButton<int>(
                    showSelectedIcon: false,
                    style: const ButtonStyle(visualDensity: VisualDensity.compact),
                    segments: const [
                      ButtonSegment(value: 0, icon: Icon(Icons.groups_rounded), label: Text('People')),
                      ButtonSegment(value: 1, icon: Icon(Icons.receipt_long_rounded), label: Text('Bills')),
                      ButtonSegment(value: 2, icon: Icon(Icons.build_rounded), label: Text('Repairs')),
                    ],
                    selected: {section},
                    onSelectionChanged: (s) => widget.section.value = s.first,
                  ),
                ),
              ]),
            ),
            Expanded(
              child: IndexedStack(index: section, children: [
                const HouseholdTab(embedded: true),
                BillsTab(key: _bills),
                MaintenanceTab(key: _repairs),
              ]),
            ),
          ]),
        ),
      );
}

import 'package:flutter/material.dart';

import '../../ui.dart';
import 'access_tab.dart';
import 'deliveries_tab.dart';
import 'parking_tab.dart';

/// Everything that comes through a gate: visitor/ride passes, deliveries and reserved parking.
class AccessHub extends StatefulWidget {
  const AccessHub({super.key, required this.pendingDeliveries, required this.section});
  final int pendingDeliveries;

  /// 0 = passes, 1 = deliveries, 2 = parking. Lets the shell jump straight to a section.
  final ValueNotifier<int> section;

  @override
  State<AccessHub> createState() => _AccessHubState();
}

class _AccessHubState extends State<AccessHub> {
  @override
  Widget build(BuildContext context) {
    return SafeArea(
      bottom: false,
      child: ValueListenableBuilder<int>(
        valueListenable: widget.section,
        builder: (_, section, _) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Text('Gate access', style: TextStyle(fontSize: 26, fontWeight: FontWeight.w800)),
              const SizedBox(height: 8),
              SizedBox(
                width: double.infinity,
                child: SegmentedButton<int>(
                showSelectedIcon: false,
                style: const ButtonStyle(visualDensity: VisualDensity.compact),
                segments: [
                  const ButtonSegment(value: 0, label: Text('Passes')),
                  ButtonSegment(
                    value: 1,
                    label: Badge(
                      isLabelVisible: widget.pendingDeliveries > 0,
                      backgroundColor: amber,
                      label: Text('${widget.pendingDeliveries}'),
                      offset: const Offset(10, -6),
                      child: const Text('Deliveries'),
                    ),
                  ),
                  const ButtonSegment(value: 2, label: Text('Parking')),
                ],
                selected: {section},
                onSelectionChanged: (s) => widget.section.value = s.first,
              ),
              ),
            ]),
          ),
          Expanded(
            child: IndexedStack(index: section, children: const [
              AccessTab(embedded: true),
              DeliveriesTab(embedded: true),
              ParkingTab(),
            ]),
          ),
        ]),
      ),
    );
  }
}

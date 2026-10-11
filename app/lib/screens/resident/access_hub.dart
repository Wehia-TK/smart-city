import 'package:flutter/material.dart';

import '../../ui.dart';
import 'access_tab.dart';
import 'deliveries_tab.dart';

/// Everything that comes through the gate: visitor/ride passes and deliveries.
class AccessHub extends StatefulWidget {
  const AccessHub({super.key, required this.pendingDeliveries, required this.section});
  final int pendingDeliveries;

  /// 0 = passes, 1 = deliveries. Lets the shell jump straight to deliveries.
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
            child: Row(children: [
              const Expanded(child: Text('Gate access', style: TextStyle(fontSize: 26, fontWeight: FontWeight.w800))),
              SegmentedButton<int>(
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
                ],
                selected: {section},
                onSelectionChanged: (s) => widget.section.value = s.first,
              ),
            ]),
          ),
          Expanded(
            child: IndexedStack(index: section, children: const [
              AccessTab(embedded: true),
              DeliveriesTab(embedded: true),
            ]),
          ),
        ]),
      ),
    );
  }
}

import 'package:flutter/material.dart';

import '../embed/html_frame.dart';
import 'live_cards.dart';

/// 3D compound map. Highlights [unit], colours parking spots from live data and
/// reports taps on the highlighted unit through [onOpenUnit].
class CompoundMap extends StatefulWidget {
  const CompoundMap({super.key, this.unit, this.controller, this.active = true, this.onOpenUnit, this.onOpenFacility});
  final String? unit;
  final HtmlFrameController? controller;
  final bool active;
  final void Function(String unit)? onOpenUnit;
  final void Function(String facility)? onOpenFacility;

  @override
  State<CompoundMap> createState() => _CompoundMapState();
}

class _CompoundMapState extends State<CompoundMap> {
  late final HtmlFrameController _frame = widget.controller ?? HtmlFrameController();

  @override
  void didUpdateWidget(CompoundMap old) {
    super.didUpdateWidget(old);
    // Coming back to this screen: fly the camera back out from the unit it zoomed into.
    if (!old.active && widget.active) _frame.send({'type': 'reset_view'});
  }

  void _onMessage(Map<String, dynamic> msg) {
    if (msg['type'] == 'open_unit') widget.onOpenUnit?.call(msg['unit'] as String);
    if (msg['type'] == 'open_facility') widget.onOpenFacility?.call(msg['id'] as String);
  }

  @override
  Widget build(BuildContext context) {
    return Stack(children: [
      Positioned.fill(
        child: HtmlFrame(
          src: 'three/compound.html?unit=${widget.unit ?? ''}',
          controller: _frame,
          active: widget.active,
          onMessage: _onMessage,
        ),
      ),
      // Invisible pollers that forward parking state and active alerts into the 3D scene.
      Offstage(
        child: Poller(
          path: '/api/parking',
          onData: (d) => _frame.send({'type': 'parking', 'spots': d['spots']}),
          builder: (_, _) => const SizedBox.shrink(),
        ),
      ),
      Offstage(
        child: Poller(
          path: '/api/alerts/active',
          every: const Duration(seconds: 3),
          onData: (d) => _frame.send({
            'type': 'alerts',
            'alerts': [for (final a in d as List) {'building': a['building'], 'label': a['label']}],
          }),
          builder: (_, _) => const SizedBox.shrink(),
        ),
      ),
    ]);
  }
}

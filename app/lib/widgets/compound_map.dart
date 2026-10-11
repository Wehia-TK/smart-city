import 'dart:async';

import 'package:flutter/material.dart';

import '../api.dart';
import '../embed/html_frame.dart';
import 'live_cards.dart';

/// 3D compound map. Highlights [unit], mirrors live parking, alerts and the gate (cars queue
/// for real passes and drive in when the guard lets them), and reports taps.
class CompoundMap extends StatefulWidget {
  const CompoundMap({
    super.key,
    this.unit,
    this.controller,
    this.active = true,
    this.focusGate = false,
    this.onOpenUnit,
    this.onOpenFacility,
    this.onCarTap,
  });
  final String? unit;
  final HtmlFrameController? controller;
  final bool active;

  /// Start the camera at the main gate (security console).
  final bool focusGate;
  final void Function(String unit)? onOpenUnit;
  final void Function(String facility)? onOpenFacility;

  /// A car waiting at / driving through the gate was tapped: {id, kind, unit, name, plate, company, state}.
  final void Function(Map<String, dynamic> car)? onCarTap;

  @override
  State<CompoundMap> createState() => _CompoundMapState();
}

class _CompoundMapState extends State<CompoundMap> {
  late final HtmlFrameController _frame = widget.controller ?? HtmlFrameController();
  Timer? _gateTimer;
  double? _since;
  bool _polling = false;

  @override
  void initState() {
    super.initState();
    _pollGate();
    _gateTimer = Timer.periodic(const Duration(seconds: 2), (_) => _pollGate());
  }

  @override
  void dispose() {
    _gateTimer?.cancel();
    super.dispose();
  }

  /// Gate queue + events since the last poll, forwarded to the 3D scene.
  Future<void> _pollGate() async {
    if (_polling || !widget.active) return;
    _polling = true;
    try {
      final res = await api.get('/api/gate/live${_since == null ? '' : '?since=$_since'}') as Map;
      _since = (res['now'] as num).toDouble();
      _frame.send({'type': 'gate_live', 'queue': res['queue'], 'events': res['events']});
    } catch (_) {
    } finally {
      _polling = false;
    }
  }

  @override
  void didUpdateWidget(CompoundMap old) {
    super.didUpdateWidget(old);
    // Coming back to this screen: fly the camera back out from the unit it zoomed into.
    if (!old.active && widget.active) _frame.send({'type': 'reset_view'});
  }

  void _onMessage(Map<String, dynamic> msg) {
    switch (msg['type']) {
      case 'open_unit':
        widget.onOpenUnit?.call(msg['unit'] as String);
      case 'open_facility':
        widget.onOpenFacility?.call(msg['id'] as String);
      case 'car_tap':
        widget.onCarTap?.call(msg);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Stack(children: [
      Positioned.fill(
        child: HtmlFrame(
          src: 'three/compound.html?unit=${widget.unit ?? ''}${widget.focusGate ? '&focus=gate' : ''}',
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

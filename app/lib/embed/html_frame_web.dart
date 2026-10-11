import 'dart:js_interop';
import 'dart:ui_web' as ui_web;

import 'package:flutter/material.dart';
import 'package:web/web.dart' as web;

import 'popup_guard.dart';

/// Lets the parent widget push messages into the embedded page.
class HtmlFrameController {
  _HtmlFrameState? _state;
  void send(Map<String, Object?> message) => _state?._send(message);
}

class HtmlFrame extends StatefulWidget {
  const HtmlFrame({super.key, required this.src, this.onMessage, this.controller, this.allowCamera = false, this.active = true});

  /// Path relative to the web root, e.g. `three/apartment.html?unit=C-302`.
  final String src;
  final void Function(Map<String, dynamic> message)? onMessage;
  final HtmlFrameController? controller;
  final bool allowCamera;

  /// False while the frame is off screen (e.g. another tab is selected). The page
  /// stops its render loop so hidden 3D scenes cost nothing.
  final bool active;

  @override
  State<HtmlFrame> createState() => _HtmlFrameState();
}

class _HtmlFrameState extends State<HtmlFrame> with AutomaticKeepAliveClientMixin {
  // Lists drop off-screen children; keep the embedded page (3D scene, scanner) alive instead
  // of reloading it every time it scrolls out of view.
  @override
  bool get wantKeepAlive => true;

  static int _next = 0;
  late final String _fid = 'f${_next++}';
  late final String _viewType = 'html-frame-$_fid';
  late final web.HTMLIFrameElement _frame;
  late final JSFunction _listener = _onMessage.toJS;
  bool _ready = false;
  final List<Map<String, Object?>> _queue = [];

  @override
  void initState() {
    super.initState();
    widget.controller?._state = this;
    final sep = widget.src.contains('?') ? '&' : '?';
    _frame = web.HTMLIFrameElement()
      ..src = '${widget.src}${sep}fid=$_fid'
      ..style.border = 'none'
      ..style.width = '100%'
      ..style.height = '100%';
    if (widget.allowCamera) _frame.allow = 'camera; autoplay';
    ui_web.platformViewRegistry.registerViewFactory(_viewType, (int _) => _frame);
    web.window.addEventListener('message', _listener);
    if (!widget.active) _send({'type': 'active', 'value': false});
    openPopups.addListener(_syncPointer);
    _syncPointer();
  }

  // While a dialog or sheet is open, let taps reach it instead of this iframe.
  void _syncPointer() => _frame.style.pointerEvents = openPopups.value > 0 ? 'none' : 'auto';

  @override
  void didUpdateWidget(HtmlFrame old) {
    super.didUpdateWidget(old);
    if (old.controller != widget.controller) {
      old.controller?._state = null;
      widget.controller?._state = this;
    }
    if (old.active != widget.active) _send({'type': 'active', 'value': widget.active});
  }

  void _onMessage(web.MessageEvent event) {
    final data = event.data.dartify();
    if (data is! Map || data['fid'] != _fid) return;
    final msg = data.map((k, v) => MapEntry(k.toString(), v));
    if (msg['type'] == 'ready') {
      _ready = true;
      _queue.forEach(_post);
      _queue.clear();
    }
    widget.onMessage?.call(msg);
  }

  void _send(Map<String, Object?> message) => _ready ? _post(message) : _queue.add(message);

  void _post(Map<String, Object?> message) => _frame.contentWindow?.postMessage(message.jsify(), '*'.toJS);

  @override
  void dispose() {
    web.window.removeEventListener('message', _listener);
    openPopups.removeListener(_syncPointer);
    if (widget.controller?._state == this) widget.controller?._state = null;
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    return HtmlElementView(viewType: _viewType);
  }
}

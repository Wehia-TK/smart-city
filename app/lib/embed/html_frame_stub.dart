import 'package:flutter/material.dart';

class HtmlFrameController {
  void send(Map<String, Object?> message) {}
}

class HtmlFrame extends StatelessWidget {
  const HtmlFrame({super.key, required this.src, this.onMessage, this.controller, this.allowCamera = false, this.active = true});

  final String src;
  final void Function(Map<String, dynamic> message)? onMessage;
  final HtmlFrameController? controller;
  final bool allowCamera;
  final bool active;

  @override
  Widget build(BuildContext context) => const Center(child: Text('3D view is available in the web app'));
}

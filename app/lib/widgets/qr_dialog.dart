import 'dart:async';

import 'package:flutter/material.dart';
import 'package:qr_flutter/qr_flutter.dart';

import '../api.dart';
import '../ui.dart';

/// Shows a gate QR code.
///
/// [path] returns `{token, expires_at}`. Personal (member) codes are short-lived and
/// refresh every 30 s, so a screenshot can't be shared; pass codes stay fixed until expiry.
Future<void> showQrDialog(BuildContext context,
    {required String title, required String subtitle, required String path, bool rotating = false}) {
  return showDialog(
    context: context,
    builder: (_) => _QrDialog(title: title, subtitle: subtitle, path: path, rotating: rotating),
  );
}

class _QrDialog extends StatefulWidget {
  const _QrDialog({required this.title, required this.subtitle, required this.path, required this.rotating});
  final String title, subtitle, path;
  final bool rotating;

  @override
  State<_QrDialog> createState() => _QrDialogState();
}

class _QrDialogState extends State<_QrDialog> {
  static const _period = 30;
  String? _token;
  Object? _expires;
  String? _error;
  int _left = _period;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _load();
    if (widget.rotating) {
      _timer = Timer.periodic(const Duration(seconds: 1), (_) {
        setState(() => _left--);
        if (_left <= 0) _load();
      });
    }
  }

  Future<void> _load() async {
    try {
      final res = await api.get(widget.path);
      if (!mounted) return;
      setState(() {
        _token = res['token'] as String;
        _expires = res['expires_at'];
        _left = _period;
        _error = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Dialog(
      insetPadding: const EdgeInsets.all(20),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(24, 24, 24, 16),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          Text(widget.title, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800), textAlign: TextAlign.center),
          const SizedBox(height: 4),
          Text(widget.subtitle, style: const TextStyle(color: Color(0xFF667085)), textAlign: TextAlign.center),
          const SizedBox(height: 18),
          SizedBox(
            width: 260,
            height: 260,
            child: _error != null
                ? Center(child: Text(_error!, textAlign: TextAlign.center, style: const TextStyle(color: danger)))
                : _token == null
                    ? const Center(child: CircularProgressIndicator())
                    : QrImageView(
                        data: _token!,
                        size: 260,
                        backgroundColor: Colors.white,
                        eyeStyle: const QrEyeStyle(eyeShape: QrEyeShape.square, color: Color(0xFF0F172A)),
                        dataModuleStyle: const QrDataModuleStyle(
                            dataModuleShape: QrDataModuleShape.square, color: Color(0xFF0F172A)),
                      ),
          ),
          const SizedBox(height: 14),
          if (widget.rotating) ...[
            ClipRRect(
              borderRadius: BorderRadius.circular(4),
              child: LinearProgressIndicator(value: _left / _period, minHeight: 6),
            ),
            const SizedBox(height: 6),
            Text('Refreshes in ${_left}s · screenshots stop working',
                style: const TextStyle(fontSize: 12, color: Color(0xFF667085))),
          ] else if (_expires != null)
            Text('Valid until ${whenLabel(_expires).replaceFirst('today ', '')} · ${remaining(_expires)}',
                style: const TextStyle(fontSize: 12, color: Color(0xFF667085))),
          const SizedBox(height: 8),
          TextButton(onPressed: () => Navigator.pop(context), child: const Text('Close')),
        ]),
      ),
    );
  }
}

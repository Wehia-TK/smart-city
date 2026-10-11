import 'dart:async';

import 'package:flutter/material.dart';

import '../../api.dart';
import '../../embed/html_frame.dart';
import '../../sfx.dart';
import '../../ui.dart';
import '../../widgets/community.dart';

/// Unit control: an interactive 3D apartment plus matching switches.
/// Both stay in sync with the server, so a change on one device shows on the other.
class MyHomeTab extends StatefulWidget {
  const MyHomeTab({super.key, this.active = true});
  final bool active;

  @override
  State<MyHomeTab> createState() => _MyHomeTabState();
}

class _MyHomeTabState extends State<MyHomeTab> {
  final _frame = HtmlFrameController();
  Map<String, dynamic> _state = {};
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _load();
    _timer = Timer.periodic(const Duration(seconds: 3), (_) => _load());
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  // Background refreshes must never undo a tap. Each local change bumps _seq; a refresh
  // that started before the latest change is discarded, and refreshes are ignored for a
  // few seconds after a change (a Vercel instance can serve data up to 4 s old).
  int _seq = 0;
  DateTime _quietUntil = DateTime(0);

  Future<void> _load({bool force = false}) async {
    final seq = _seq;
    try {
      final s = Map<String, dynamic>.from(await api.get('/api/home') as Map);
      if (!mounted || seq != _seq) return;
      if (!force && DateTime.now().isBefore(_quietUntil)) return;
      _apply(s);
    } catch (_) {}
  }

  void _apply(Map<String, dynamic> s) {
    if (_sameState(s)) return;
    setState(() => _state = s);
    _frame.send({'type': 'state', 'state': s});
  }

  bool _sameState(Map<String, dynamic> s) =>
      s.length == _state.length && s.entries.every((e) => _state[e.key] == e.value);

  Future<void> _set(String key, Object value, {bool fromScene = false}) async {
    if (!fromScene) sfxDevice(key, value);
    final seq = ++_seq;
    _quietUntil = DateTime.now().add(const Duration(seconds: 5));
    setState(() => _state = {..._state, key: value});
    _frame.send({'type': 'state', 'state': _state});
    final res = await guard(context, () => api.post('/api/home', {key: value}));
    if (!mounted || seq != _seq) return;          // a newer tap is in flight; its reply wins
    if (res != null) {
      _apply(Map<String, dynamic>.from(res as Map));
    } else {
      _quietUntil = DateTime(0);
      _load(force: true);                          // the change failed: show the real state
    }
  }

  void _onFrame(Map<String, dynamic> msg) {
    if (msg['type'] == 'toggle') _set(msg['key'] as String, msg['value'] as bool, fromScene: true);
    if (msg['type'] == 'ready' && _state.isNotEmpty) _frame.send({'type': 'state', 'state': _state});
  }

  bool _on(String k) => _state[k] == true;

  @override
  Widget build(BuildContext context) {
    final unit = api.user!['unit'];
    final lightsOn = ['light_living', 'light_kitchen', 'light_bedroom', 'light_bathroom'].where(_on).length;
    return SafeArea(
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
        children: [
          const StorageWarning(),
          Text('My home · $unit', style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w800)),
          const SizedBox(height: 4),
          Text('$lightsOn light${lightsOn == 1 ? '' : 's'} on · door ${_on('door_locked') ? 'locked' : 'unlocked'}',
              style: const TextStyle(color: Color(0xFF667085))),
          const SizedBox(height: 12),
          ClipRRect(
            borderRadius: BorderRadius.circular(16),
            child: SizedBox(height: 340, child: HtmlFrame(src: 'three/apartment.html', controller: _frame, onMessage: _onFrame, active: widget.active)),
          ),
          const SizedBox(height: 12),
          const EnergyCard(),
          const SectionTitle('Lights'),
          _toggle(Icons.weekend_rounded, 'Living room', 'light_living', amber),
          _toggle(Icons.kitchen_rounded, 'Kitchen', 'light_kitchen', amber),
          _toggle(Icons.bed_rounded, 'Bedroom', 'light_bedroom', amber),
          _toggle(Icons.bathtub_rounded, 'Bathroom', 'light_bathroom', amber),
          const SectionTitle('Entertainment'),
          _toggle(Icons.tv_rounded, 'Living room TV', 'tv_on', const Color(0xFF6366F1)),
          _toggle(Icons.curtains_rounded, 'Bedroom curtains', 'curtains_open', const Color(0xFF92400E),
              onText: 'Open', offText: 'Closed'),
          const SectionTitle('Security & climate'),
          _tile(
            icon: _on('door_locked') ? Icons.lock_rounded : Icons.lock_open_rounded,
            color: _on('door_locked') ? success : danger,
            title: 'Front door',
            subtitle: _on('door_locked') ? 'Locked' : 'Unlocked',
            value: _on('door_locked'),
            onChanged: (v) => _set('door_locked', v),
          ),
          _toggle(Icons.door_sliding_rounded, 'Balcony door', 'window_open', const Color(0xFF0284C7),
              onText: 'Open', offText: 'Closed'),
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Card(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(16, 8, 8, 8),
                child: Row(children: [
                  IconBadge(Icons.ac_unit_rounded, color: _on('ac_on') ? const Color(0xFF0284C7) : const Color(0xFF98A2B3)),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      const Text('Bedroom AC', style: TextStyle(fontWeight: FontWeight.w600)),
                      Text(_on('ac_on') ? 'Cooling to ${_state['ac_temp']}°C' : 'Off',
                          style: const TextStyle(fontSize: 13, color: Color(0xFF667085))),
                    ]),
                  ),
                  IconButton(
                    onPressed: _on('ac_on') ? () => _set('ac_temp', ((_state['ac_temp'] as num) - 1).toInt()) : null,
                    icon: const Icon(Icons.remove_circle_outline),
                  ),
                  IconButton(
                    onPressed: _on('ac_on') ? () => _set('ac_temp', ((_state['ac_temp'] as num) + 1).toInt()) : null,
                    icon: const Icon(Icons.add_circle_outline),
                  ),
                  Switch(value: _on('ac_on'), onChanged: (v) => _set('ac_on', v)),
                ]),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _toggle(IconData icon, String title, String key, Color color, {String onText = 'On', String offText = 'Off'}) =>
      _tile(
        icon: icon,
        color: _on(key) ? color : const Color(0xFF98A2B3),
        title: title,
        subtitle: _on(key) ? onText : offText,
        value: _on(key),
        onChanged: (v) => _set(key, v),
      );

  Widget _tile({
    required IconData icon,
    required Color color,
    required String title,
    required String subtitle,
    required bool value,
    required ValueChanged<bool> onChanged,
  }) =>
      Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: Card(
          child: SwitchListTile(
            secondary: IconBadge(icon, color: color),
            title: Text(title, style: const TextStyle(fontWeight: FontWeight.w600)),
            subtitle: Text(subtitle),
            value: value,
            onChanged: onChanged,
          ),
        ),
      );
}

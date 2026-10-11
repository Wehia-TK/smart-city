import 'package:flutter/material.dart';

import 'api.dart';
import 'sfx.dart';

// ------------------------------------------------------------------ theme

const brand = Color(0xFF0F766E);
const amber = Color(0xFFF59E0B);
const danger = Color(0xFFDC2626);
const success = Color(0xFF16A34A);

ThemeData buildTheme() {
  final scheme = ColorScheme.fromSeed(seedColor: brand, primary: brand, surface: const Color(0xFFF7F8FA));
  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    scaffoldBackgroundColor: const Color(0xFFF2F4F7),
    appBarTheme: const AppBarTheme(
      backgroundColor: Color(0xFFF2F4F7),
      surfaceTintColor: Colors.transparent,
      centerTitle: false,
      titleTextStyle: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: Color(0xFF0F172A)),
    ),
    cardTheme: CardThemeData(
      color: Colors.white,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: Color(0xFFE4E7EC)),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: Colors.white,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
      contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size(0, 48),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(0, 48),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      ),
    ),
    navigationBarTheme: const NavigationBarThemeData(backgroundColor: Colors.white, indicatorColor: Color(0xFFCCEDE9)),
  );
}

// ------------------------------------------------------------------ helpers

DateTime fromEpoch(Object? s) => DateTime.fromMillisecondsSinceEpoch(((s as num?) ?? 0).toInt() * 1000);

/// Wraps text in a Unicode first-strong isolate so Arabic plates don't reorder the surrounding English.
String iso(Object? s) => '\u2068$s\u2069';

String two(int n) => n.toString().padLeft(2, '0');

const _weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const _months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/// `2026-10-14` for API calls.
String isoDate(DateTime d) => '${d.year}-${two(d.month)}-${two(d.day)}';

/// "Today", "Tomorrow" or "Tue 14 Oct".
String dayLabel(DateTime d) {
  final today = DateTime.now();
  final diff = DateTime(d.year, d.month, d.day).difference(DateTime(today.year, today.month, today.day)).inDays;
  if (diff == 0) return 'Today';
  if (diff == 1) return 'Tomorrow';
  return '${_weekdays[d.weekday - 1]} ${d.day} ${_months[d.month - 1]}';
}

String hourRange(int h) => '${two(h)}:00–${two(h + 1)}:00';

String egp(num v) {
  final s = v.round().toString().replaceAllMapped(RegExp(r'\B(?=(\d{3})+(?!\d))'), (_) => ',');
  return 'EGP $s';
}

String timeOf(DateTime t) => '${two(t.hour)}:${two(t.minute)}';

String whenLabel(Object? epoch) {
  final t = fromEpoch(epoch);
  final now = DateTime.now();
  final diff = now.difference(t);
  if (diff.inSeconds < 60 && !diff.isNegative) return 'just now';
  if (diff.inMinutes < 60 && !diff.isNegative) return '${diff.inMinutes} min ago';
  final sameDay = t.year == now.year && t.month == now.month && t.day == now.day;
  if (sameDay) return 'today ${timeOf(t)}';
  return '${t.day}/${t.month} ${timeOf(t)}';
}

String remaining(Object? epoch) {
  final d = fromEpoch(epoch).difference(DateTime.now());
  if (d.isNegative) return 'expired';
  if (d.inHours >= 1) return '${d.inHours}h ${d.inMinutes % 60}m left';
  return '${d.inMinutes}m left';
}

void toast(BuildContext context, String message, {bool error = false}) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(
      content: Text(message),
      behavior: SnackBarBehavior.floating,
      backgroundColor: error ? danger : const Color(0xFF0F172A),
    ));
}

/// Runs an API call and shows its error as a snackbar. Returns null on failure.
Future<T?> guard<T>(BuildContext context, Future<T> Function() call) async {
  try {
    return await call();
  } on ApiException catch (e) {
    sfx('error');
    if (context.mounted) toast(context, e.message, error: true);
    return null;
  }
}

// ------------------------------------------------------------------ widgets

class SectionTitle extends StatelessWidget {
  const SectionTitle(this.text, {super.key, this.trailing});
  final String text;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(4, 20, 4, 10),
        child: Row(children: [
          Expanded(
            child: Text(text,
                style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: Color(0xFF344054))),
          ),
          ?trailing,
        ]),
      );
}

class StatusChip extends StatelessWidget {
  const StatusChip(this.label, this.color, {super.key});
  final String label;
  final Color color;

  factory StatusChip.forStatus(String status) {
    final color = switch (status) {
      'active' || 'approved' || 'granted' => success,
      'pending' => amber,
      'used' => const Color(0xFF6366F1),
      _ => const Color(0xFF98A2B3),
    };
    return StatusChip(status[0].toUpperCase() + status.substring(1), color);
  }

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 3),
        decoration: BoxDecoration(color: color.withValues(alpha: .12), borderRadius: BorderRadius.circular(20)),
        child: Text(label, style: TextStyle(color: color, fontSize: 12, fontWeight: FontWeight.w600)),
      );
}

class EmptyState extends StatelessWidget {
  const EmptyState(this.icon, this.text, {super.key});
  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 28),
        child: Column(children: [
          Icon(icon, size: 36, color: const Color(0xFF98A2B3)),
          const SizedBox(height: 8),
          Text(text, textAlign: TextAlign.center, style: const TextStyle(color: Color(0xFF667085))),
        ]),
      );
}

class IconBadge extends StatelessWidget {
  const IconBadge(this.icon, {super.key, this.color = brand, this.size = 40});
  final IconData icon;
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) => Container(
        width: size,
        height: size,
        decoration: BoxDecoration(color: color.withValues(alpha: .12), borderRadius: BorderRadius.circular(size * .3)),
        child: Icon(icon, color: color, size: size * .55),
      );
}

/// Centers content at phone width on wide screens.
class PhoneWidth extends StatelessWidget {
  const PhoneWidth({super.key, required this.child, this.maxWidth = 520, this.shrinkHeight = false});
  final Widget child;
  final double maxWidth;

  /// Size to the child's height instead of filling (needed for bottom bars).
  final bool shrinkHeight;

  @override
  Widget build(BuildContext context) => Center(
        heightFactor: shrinkHeight ? 1 : null,
        child: ConstrainedBox(constraints: BoxConstraints(maxWidth: maxWidth), child: child),
      );
}

IconData passIcon(String type) => switch (type) {
      'ride' => Icons.local_taxi_rounded,
      'delivery' => Icons.delivery_dining_rounded,
      _ => Icons.person_rounded,
    };

IconData relationIcon(String? relation) => switch (relation) {
      'owner' => Icons.verified_user_rounded,
      'driver' => Icons.drive_eta_rounded,
      'nanny' || 'housekeeper' => Icons.cleaning_services_rounded,
      _ => Icons.family_restroom_rounded,
    };

/// Speaker button that mutes / unmutes sound effects (remembered on this device).
class SoundToggle extends StatefulWidget {
  const SoundToggle({super.key});

  @override
  State<SoundToggle> createState() => _SoundToggleState();
}

class _SoundToggleState extends State<SoundToggle> {
  bool _muted = sfxMuted();

  @override
  Widget build(BuildContext context) => IconButton(
        tooltip: _muted ? 'Sound off' : 'Sound on',
        onPressed: () {
          setState(() => _muted = !_muted);
          sfxSetMuted(_muted);
          if (!_muted) sfx('toggle_on');
        },
        icon: Icon(_muted ? Icons.volume_off_rounded : Icons.volume_up_rounded),
      );
}

/// Warns when the server can't share data between requests (Vercel without Upstash Redis),
/// which makes switches and lists flip between different copies of the data.
class StorageWarning extends StatelessWidget {
  const StorageWarning({super.key});

  static final Future<dynamic> _health = api.get('/api/health').catchError((_) => null);

  @override
  Widget build(BuildContext context) => FutureBuilder<dynamic>(
        future: _health,
        builder: (_, snap) {
          if (snap.data is! Map || snap.data['storage'] != 'ephemeral') return const SizedBox.shrink();
          return Container(
            margin: const EdgeInsets.only(bottom: 12),
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(color: const Color(0xFFFFF7ED), borderRadius: BorderRadius.circular(12),
                border: Border.all(color: const Color(0xFFFDBA74))),
            child: const Row(children: [
              Icon(Icons.warning_amber_rounded, color: Color(0xFFC2410C)),
              SizedBox(width: 10),
              Expanded(
                child: Text('Data isn\'t shared on this deployment yet, so changes may flip back. '
                    'Add Upstash Redis to the Vercel project (see README).',
                    style: TextStyle(fontSize: 13, color: Color(0xFF9A3412))),
              ),
            ]),
          );
        },
      );
}

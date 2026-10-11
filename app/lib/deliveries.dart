import 'package:flutter/material.dart';

import 'api.dart';
import 'sfx.dart';
import 'ui.dart';

/// Shared state for answering couriers, used by both the arrival popup and the Deliveries
/// list so they never disagree:
/// - answers show immediately and buttons disable while the request is in flight;
/// - a refresh that still says "pending" (served before the answer landed, e.g. by
///   another Vercel instance) can't bring the buttons back;
/// - a delivery someone else in the household already answered gives a friendly
///   message instead of an error.
class Deliveries {
  Deliveries._();

  static final Map<String, String> _decided = {};   // id -> 'approved' / 'rejected'
  static final Set<String> _busy = {};

  /// Bumps whenever local delivery state changes, so lists can rebuild.
  static final ValueNotifier<int> changes = ValueNotifier(0);

  static bool isBusy(Map d) => _busy.contains(d['id']);

  /// The status to show: the server's, unless we answered and the server hasn't caught up.
  static String statusOf(Map d) => d['status'] == 'pending' ? (_decided[d['id']] ?? 'pending') : d['status'] as String;

  static bool isPending(Map d) => statusOf(d) == 'pending';

  static void _changed() => changes.value++;

  /// Sends the resident's answer. Returns true if this answer was recorded.
  static Future<bool> respond(BuildContext context, Map d, bool approve) async {
    final id = d['id'] as String;
    if (_busy.contains(id) || !isPending(d)) return false;
    _busy.add(id);
    _decided[id] = approve ? 'approved' : 'rejected';
    _changed();
    try {
      await api.post('/api/deliveries/$id/respond', {'approve': approve});
      sfx(approve ? 'granted' : 'tap');
      if (context.mounted) toast(context, approve ? 'Gate opened for the courier' : 'Delivery rejected');
      return true;
    } on ApiException catch (e) {
      if (e.status == 409) {
        // Already answered (e.g. by another household member). Show the server's answer.
        _decided.remove(id);
        sfx('tap');
        if (context.mounted) toast(context, 'Someone in your household already answered this delivery');
      } else {
        _decided.remove(id);
        sfx('error');
        if (context.mounted) toast(context, e.message, error: true);
      }
      return false;
    } finally {
      _busy.remove(id);
      _changed();
    }
  }
}

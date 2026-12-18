import 'package:flutter_test/flutter_test.dart';
import 'package:smart_compound/ui.dart';

void main() {
  group('formatting helpers', () {
    test('two pads single digits', () {
      expect(two(3), '03');
      expect(two(12), '12');
    });

    test('isoDate is the API date format', () {
      expect(isoDate(DateTime(2026, 1, 5)), '2026-01-05');
    });

    test('hourRange spans one hour', () {
      expect(hourRange(9), '09:00–10:00');
    });

    test('egp groups thousands and rounds', () {
      expect(egp(0), 'EGP 0');
      expect(egp(1234567.4), 'EGP 1,234,567');
    });

    test('dayLabel names today and tomorrow', () {
      final now = DateTime.now();
      expect(dayLabel(now), 'Today');
      expect(dayLabel(now.add(const Duration(days: 1))), 'Tomorrow');
    });

    test('timeOf is HH:MM', () {
      expect(timeOf(DateTime(2026, 1, 1, 7, 5)), '07:05');
    });
  });
}

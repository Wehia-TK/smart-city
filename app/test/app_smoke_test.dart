import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:smart_compound/main.dart';

void main() {
  testWidgets('without a saved session the app opens on the sign-in screen', (tester) async {
    SharedPreferences.setMockInitialValues({});

    await tester.pumpWidget(const SmartCompoundApp());
    await tester.pumpAndSettle();

    expect(find.text('Smart Compound'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Sign in'), findsOneWidget);
  });
}

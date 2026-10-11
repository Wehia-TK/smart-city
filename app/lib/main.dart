import 'package:flutter/material.dart';

import 'api.dart';
import 'embed/popup_guard.dart';
import 'screens/admin_shell.dart';
import 'screens/login.dart';
import 'screens/resident_shell.dart';
import 'screens/security_shell.dart';
import 'ui.dart';

void main() => runApp(const SmartCompoundApp());

class SmartCompoundApp extends StatelessWidget {
  const SmartCompoundApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'Smart Compound',
        debugShowCheckedModeBanner: false,
        theme: buildTheme(),
        navigatorObservers: [PopupGuard()],
        home: const AppRoot(),
      );
}

/// Restores the session, then shows the shell for the signed-in user's role.
class AppRoot extends StatefulWidget {
  const AppRoot({super.key});

  @override
  State<AppRoot> createState() => _AppRootState();
}

class _AppRootState extends State<AppRoot> {
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    api.restore().whenComplete(() => setState(() => _loading = false));
  }

  Future<void> _signOut() async {
    await api.signOut();
    setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) return const Scaffold(body: Center(child: CircularProgressIndicator()));
    if (!api.signedIn) return LoginScreen(onSignedIn: () => setState(() {}));
    return switch (api.role) {
      'security' => SecurityShell(onSignOut: _signOut),
      'admin' => AdminShell(onSignOut: _signOut),
      _ => ResidentShell(onSignOut: _signOut),
    };
  }
}

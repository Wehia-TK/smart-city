import 'package:flutter/material.dart';

import '../api.dart';
import '../ui.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key, required this.onSignedIn});
  final VoidCallback onSignedIn;

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false;
  List<Map<String, dynamic>> _accounts = [];

  @override
  void initState() {
    super.initState();
    api.get('/api/demo/accounts').then((list) {
      if (mounted) setState(() => _accounts = List<Map<String, dynamic>>.from(list as List));
    }).catchError((_) {});
  }

  Future<void> _signIn([String? email, String? password]) async {
    setState(() => _busy = true);
    await guard(context, () => api.signIn(email ?? _email.text.trim(), password ?? _password.text));
    if (!mounted) return;
    setState(() => _busy = false);
    if (api.signedIn) widget.onSignedIn();
  }

  Future<void> _reset() async {
    final ok = await guard(context, () => api.post('/api/demo/reset'));
    if (ok != null && mounted) toast(context, 'Demo data restored');
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: PhoneWidth(
          maxWidth: 440,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(24, 48, 24, 24),
            children: [
              Row(children: [
                Container(
                  width: 52,
                  height: 52,
                  decoration: BoxDecoration(color: brand, borderRadius: BorderRadius.circular(16)),
                  child: const Icon(Icons.apartment_rounded, color: Colors.white, size: 30),
                ),
                const SizedBox(width: 14),
                const Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text('Smart Compound', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w800)),
                    Text('Residents · Security · Management', style: TextStyle(color: Color(0xFF667085))),
                  ]),
                ),
              ]),
              const SizedBox(height: 36),
              TextField(
                controller: _email,
                keyboardType: TextInputType.emailAddress,
                decoration: const InputDecoration(labelText: 'Email', prefixIcon: Icon(Icons.mail_outline)),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: _password,
                obscureText: true,
                onSubmitted: (_) => _signIn(),
                decoration: const InputDecoration(labelText: 'Password', prefixIcon: Icon(Icons.lock_outline)),
              ),
              const SizedBox(height: 16),
              FilledButton(onPressed: _busy ? null : _signIn, child: const Text('Sign in')),
              if (_accounts.isNotEmpty) ...[
                const SectionTitle('Demo accounts'),
                for (final a in _accounts)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Card(
                      child: ListTile(
                        leading: IconBadge(_roleIcon(a['role'] as String)),
                        title: Text(a['name'] as String, style: const TextStyle(fontWeight: FontWeight.w600)),
                        subtitle: Text(_roleLabel(a)),
                        trailing: const Icon(Icons.arrow_forward_rounded),
                        onTap: _busy ? null : () => _signIn(a['email'] as String, a['password'] as String),
                      ),
                    ),
                  ),
                Align(
                  child: TextButton.icon(
                    onPressed: _reset,
                    icon: const Icon(Icons.restart_alt_rounded, size: 18),
                    label: const Text('Reset demo data'),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }

  static IconData _roleIcon(String role) => switch (role) {
        'security' => Icons.shield_rounded,
        'admin' => Icons.admin_panel_settings_rounded,
        'member' => Icons.family_restroom_rounded,
        _ => Icons.home_rounded,
      };

  static String _roleLabel(Map<String, dynamic> a) => switch (a['role']) {
        'owner' => 'Unit owner · ${a['unit']}',
        'member' => 'Household member · ${a['unit']}',
        'security' => 'Gate security',
        _ => 'Compound management',
      };
}

import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

/// Base URL of the demo server. When the app is served by the Flask server (the
/// normal demo setup) the API is on the same origin. For `flutter run` pass
/// `--dart-define=API=http://localhost:5000`.
const _apiOverride = String.fromEnvironment('API');

class ApiException implements Exception {
  ApiException(this.message, [this.status = 0]);
  final String message;
  final int status;
  @override
  String toString() => message;
}

class Api {
  Api._();
  static final Api instance = Api._();

  /// Same origin on the web; outside a browser (tests, desktop) there is no origin, so use the
  /// local development server.
  String get base {
    if (_apiOverride.isNotEmpty) return _apiOverride;
    final here = Uri.base;
    return here.isScheme('http') || here.isScheme('https') ? here.origin : 'http://localhost:5000';
  }

  String? _token;
  Map<String, dynamic>? user;

  bool get signedIn => _token != null && user != null;
  String get role => user?['role'] as String? ?? '';
  bool get isOwner => role == 'owner';
  bool get isResident => role == 'owner' || role == 'member';

  Future<void> restore() async {
    final prefs = await SharedPreferences.getInstance();
    _token = prefs.getString('token');
    if (_token == null) return;
    try {
      user = await get('/api/me');
    } catch (_) {
      await signOut();
    }
  }

  Future<void> signIn(String email, String password) async {
    final res = await post('/api/login', {'email': email, 'password': password});
    _token = res['token'] as String;
    user = Map<String, dynamic>.from(res['user'] as Map);
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('token', _token!);
  }

  Future<void> signOut() async {
    _token = null;
    user = null;
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('token');
  }

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        if (_token != null) 'Authorization': 'Bearer $_token',
      };

  Future<dynamic> get(String path) => _send(http.get(Uri.parse('$base$path'), headers: _headers));

  Future<dynamic> post(String path, [Object? body]) =>
      _send(http.post(Uri.parse('$base$path'), headers: _headers, body: jsonEncode(body ?? {})));

  Future<dynamic> put(String path, Object body) =>
      _send(http.put(Uri.parse('$base$path'), headers: _headers, body: jsonEncode(body)));

  Future<dynamic> patch(String path, Object body) =>
      _send(http.patch(Uri.parse('$base$path'), headers: _headers, body: jsonEncode(body)));

  Future<dynamic> delete(String path) => _send(http.delete(Uri.parse('$base$path'), headers: _headers));

  Future<dynamic> _send(Future<http.Response> request) async {
    final http.Response res;
    try {
      res = await request.timeout(const Duration(seconds: 10));
    } catch (_) {
      throw ApiException('Cannot reach the server at $base');
    }
    final body = res.body.isEmpty ? null : jsonDecode(utf8.decode(res.bodyBytes));
    if (res.statusCode >= 400) {
      final msg = body is Map && body['error'] != null ? body['error'] as String : 'Request failed (${res.statusCode})';
      throw ApiException(msg, res.statusCode);
    }
    return body;
  }
}

final api = Api.instance;

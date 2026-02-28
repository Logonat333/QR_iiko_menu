import 'dart:convert';
import 'package:http/http.dart' as http;

class ApiClient {
  ApiClient(this.baseUrl);

  final String baseUrl;

  Uri _u(String path, [Map<String, dynamic>? q]) =>
      Uri.parse(baseUrl + path).replace(queryParameters: q);

  Future<dynamic> get(String path, {Map<String, dynamic>? query}) async {
    final res = await http.get(_u(path, query), headers: {
      'Content-Type': 'application/json',
    });
    if (res.statusCode >= 400) {
      throw Exception(res.body.isNotEmpty ? res.body : 'HTTP ${res.statusCode}');
    }
    return res.body.isNotEmpty ? json.decode(res.body) : null;
  }

  Future<dynamic> post(String path, Map<String, dynamic> body) async {
    final res = await http.post(_u(path),
        headers: {'Content-Type': 'application/json'},
        body: json.encode(body));
    if (res.statusCode >= 400) {
      throw Exception(res.body.isNotEmpty ? res.body : 'HTTP ${res.statusCode}');
    }
    return res.body.isNotEmpty ? json.decode(res.body) : null;
  }
}

String extractUuid(dynamic v) {
  final s = v?.toString() ?? '';
  final re = RegExp(r'[0-9a-fA-F-]{36}');
  final m = re.firstMatch(s);
  return m?.group(0) ?? s.trim();
}


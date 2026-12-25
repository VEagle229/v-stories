import 'dart:convert';
import 'package:http/http.dart' as http;
import '../models/app_models.dart';

class ApiService {
  static String _cleanBase(String rawUrl) {
    final trimmed = rawUrl.trim();
    if (trimmed.endsWith('/')) {
      return trimmed.substring(0, trimmed.length - 1);
    }
    return trimmed;
  }

  static Future<bool> checkHealth(String backendUrl) async {
    final base = _cleanBase(backendUrl);
    if (base.isEmpty) return false;
    try {
      final resp = await http
          .get(Uri.parse('$base/health'))
          .timeout(const Duration(seconds: 12));
      return resp.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  static Future<String> improveStory({
    required ApiConfig config,
    required String storyText,
  }) async {
    final base = _cleanBase(config.backendUrl);
    final resp = await http
        .post(
          Uri.parse('$base/api/improve-story'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({
            'story_text': storyText,
            'api_keys': config.toApiKeysMap(),
          }),
        )
        .timeout(const Duration(seconds: 90));

    if (resp.statusCode != 200) {
      throw Exception('AI Improve failed (${resp.statusCode}): ${resp.body}');
    }
    final data = jsonDecode(resp.body) as Map<String, dynamic>;
    return (data['improved_story'] ?? storyText) as String;
  }

  static Future<String> startGeneration({
    required ApiConfig config,
    required String storyText,
    required String styleId,
    String customStylePrompt = '',
    int targetScenes = 10,
  }) async {
    final base = _cleanBase(config.backendUrl);
    final resp = await http
        .post(
          Uri.parse('$base/api/generate'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({
            'story_text': storyText,
            'style_id': styleId,
            'custom_style_prompt': customStylePrompt,
            'target_scenes': targetScenes,
            'api_keys': config.toApiKeysMap(),
          }),
        )
        .timeout(const Duration(seconds: 30));

    if (resp.statusCode != 200) {
      throw Exception('Start failed (${resp.statusCode}): ${resp.body}');
    }
    final data = jsonDecode(resp.body) as Map<String, dynamic>;
    return data['job_id'] as String;
  }

  static Future<JobStatus> fetchStatus({
    required ApiConfig config,
    required String jobId,
  }) async {
    final base = _cleanBase(config.backendUrl);
    final resp = await http
        .get(Uri.parse('$base/api/status/$jobId'))
        .timeout(const Duration(seconds: 20));
    if (resp.statusCode != 200) {
      throw Exception('Status check failed (${resp.statusCode})');
    }
    return JobStatus.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  static String fullDownloadUrl(ApiConfig config, String relativePath) {
    final base = _cleanBase(config.backendUrl);
    if (relativePath.startsWith('http')) return relativePath;
    return '$base$relativePath';
  }
}

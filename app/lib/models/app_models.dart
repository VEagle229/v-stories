import 'dart:convert';
import 'package:shared_preferences/shared_preferences.dart';

class ApiConfig {
  final String backendUrl;
  final String geminiKey1;
  final String geminiKey2;
  final String groqKey;
  final String openrouterKey;
  final String cloudflareAccountId;
  final String cloudflareApiToken;
  final String nvidiaNimKey;
  final String freesoundKey;
  final String pixabayKey;

  const ApiConfig({
    this.backendUrl = '',
    this.geminiKey1 = '',
    this.geminiKey2 = '',
    this.groqKey = '',
    this.openrouterKey = '',
    this.cloudflareAccountId = '',
    this.cloudflareApiToken = '',
    this.nvidiaNimKey = '',
    this.freesoundKey = '',
    this.pixabayKey = '',
  });

  bool get isReady =>
      backendUrl.trim().isNotEmpty &&
      (geminiKey1.trim().isNotEmpty ||
          groqKey.trim().isNotEmpty ||
          openrouterKey.trim().isNotEmpty);

  Map<String, String> toApiKeysMap() => {
        'gemini_key_1': geminiKey1.trim(),
        'gemini_key_2': geminiKey2.trim(),
        'groq_key': groqKey.trim(),
        'openrouter_key': openrouterKey.trim(),
        'cloudflare_account_id': cloudflareAccountId.trim(),
        'cloudflare_api_token': cloudflareApiToken.trim(),
        'nvidia_nim_key': nvidiaNimKey.trim(),
        'freesound_key': freesoundKey.trim(),
        'pixabay_key': pixabayKey.trim(),
      };

  Map<String, dynamic> toJson() => {
        'backendUrl': backendUrl,
        'geminiKey1': geminiKey1,
        'geminiKey2': geminiKey2,
        'groqKey': groqKey,
        'openrouterKey': openrouterKey,
        'cloudflareAccountId': cloudflareAccountId,
        'cloudflareApiToken': cloudflareApiToken,
        'nvidiaNimKey': nvidiaNimKey,
        'freesoundKey': freesoundKey,
        'pixabayKey': pixabayKey,
      };

  factory ApiConfig.fromJson(Map<String, dynamic> json) => ApiConfig(
        backendUrl: (json['backendUrl'] ?? '') as String,
        geminiKey1: (json['geminiKey1'] ?? '') as String,
        geminiKey2: (json['geminiKey2'] ?? '') as String,
        groqKey: (json['groqKey'] ?? '') as String,
        openrouterKey: (json['openrouterKey'] ?? '') as String,
        cloudflareAccountId: (json['cloudflareAccountId'] ?? '') as String,
        cloudflareApiToken: (json['cloudflareApiToken'] ?? '') as String,
        nvidiaNimKey: (json['nvidiaNimKey'] ?? '') as String,
        freesoundKey: (json['freesoundKey'] ?? '') as String,
        pixabayKey: (json['pixabayKey'] ?? '') as String,
      );

  static const String _prefKey = 'v_stories_api_config_v1';

  static Future<ApiConfig> load() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_prefKey);
    if (raw == null || raw.isEmpty) return const ApiConfig();
    try {
      return ApiConfig.fromJson(jsonDecode(raw) as Map<String, dynamic>);
    } catch (_) {
      return const ApiConfig();
    }
  }

  Future<void> save() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_prefKey, jsonEncode(toJson()));
  }
}

class StyleOption {
  final String id;
  final String title;
  final String subtitle;
  final String tag;

  const StyleOption({
    required this.id,
    required this.title,
    required this.subtitle,
    required this.tag,
  });

  static const List<StyleOption> defaults = [
    StyleOption(
      id: 'v_stories_village_hd',
      title: 'V Stories Village HD',
      subtitle: 'Gaon Day/Night + 2D Cel-Shaded',
      tag: 'MAIN',
    ),
    StyleOption(
      id: 'dream_toon_royal',
      title: 'Dream Toon Royal',
      subtitle: 'Classic Hindi Kahani & Mahal',
      tag: 'CLASSIC',
    ),
    StyleOption(
      id: 'custom',
      title: 'Custom Style',
      subtitle: 'Apna style prompt likho',
      tag: 'CUSTOM',
    ),
  ];
}

class JobStatus {
  final String jobId;
  final String status;
  final int stepIndex;
  final int progress;
  final String title;
  final String message;
  final String? videoUrl;
  final String? error;

  const JobStatus({
    required this.jobId,
    required this.status,
    required this.stepIndex,
    required this.progress,
    required this.title,
    required this.message,
    this.videoUrl,
    this.error,
  });

  factory JobStatus.fromJson(Map<String, dynamic> json) => JobStatus(
        jobId: (json['job_id'] ?? '') as String,
        status: (json['status'] ?? 'processing') as String,
        stepIndex: (json['step_index'] ?? 0) as int,
        progress: (json['progress'] ?? 0) as int,
        title: (json['title'] ?? 'V Stories Video') as String,
        message: (json['message'] ?? 'Rendering...') as String,
        videoUrl: json['video_url'] as String?,
        error: json['error'] as String?,
      );
}

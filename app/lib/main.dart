import 'dart:async';
import 'package:flutter/material.dart';
import 'models/app_models.dart';
import 'screens/create_story_screen.dart';
import 'screens/rendering_screen.dart';
import 'screens/video_ready_screen.dart';
import 'services/api_service.dart';
import 'widgets/settings_dialog.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const VStoriesApp());
}

class VStoriesApp extends StatelessWidget {
  const VStoriesApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'V Stories',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFFEA580C),
          surface: const Color(0xFFF8FAFC),
        ),
        scaffoldBackgroundColor: const Color(0xFFF8FAFC),
      ),
      home: const VStoriesHomeShell(),
    );
  }
}

enum _AppStage { create, rendering, ready }

class VStoriesHomeShell extends StatefulWidget {
  const VStoriesHomeShell({super.key});

  @override
  State<VStoriesHomeShell> createState() => _VStoriesHomeShellState();
}

class _VStoriesHomeShellState extends State<VStoriesHomeShell> {
  ApiConfig _config = const ApiConfig();
  _AppStage _stage = _AppStage.create;
  String _lastStory = '';
  JobStatus? _jobStatus;
  Timer? _pollTimer;

  @override
  void initState() {
    super.initState();
    _loadConfig();
  }

  @override
  void dispose() {
    _pollTimer?.cancel();
    super.dispose();
  }

  Future<void> _loadConfig() async {
    final loaded = await ApiConfig.load();
    if (!mounted) return;
    setState(() => _config = loaded);
  }

  Future<void> _openSettings() async {
    final updated = await showDialog<ApiConfig>(
      context: context,
      builder: (_) => SettingsDialog(initialConfig: _config),
    );
    if (updated != null && mounted) {
      setState(() => _config = updated);
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('API Keys & Backend URL save ho gaya!')),
      );
    }
  }

  Future<void> _startVideoJob(String storyText, String styleId, String customStyle) async {
    _lastStory = storyText;
    setState(() {
      _stage = _AppStage.rendering;
      _jobStatus = const JobStatus(
        jobId: '',
        status: 'processing',
        stepIndex: 0,
        progress: 2,
        title: 'V Stories Video',
        message: 'Cloud server se connect ho raha hai...',
      );
    });

    try {
      final jobId = await ApiService.startGeneration(
        config: _config,
        storyText: storyText,
        styleId: styleId,
        customStylePrompt: customStyle,
      );
      _startPolling(jobId);
    } catch (e) {
      if (!mounted) return;
      setState(() => _stage = _AppStage.create);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Start error: $e')),
      );
    }
  }

  void _startPolling(String jobId) {
    _pollTimer?.cancel();
    _pollTimer = Timer.periodic(const Duration(seconds: 3), (_) async {
      try {
        final st = await ApiService.fetchStatus(config: _config, jobId: jobId);
        if (!mounted) return;
        if (st.status == 'completed' && st.videoUrl != null) {
          _pollTimer?.cancel();
          setState(() {
            _jobStatus = st;
            _stage = _AppStage.ready;
          });
        } else if (st.status == 'failed') {
          _pollTimer?.cancel();
          setState(() => _stage = _AppStage.create);
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text(st.error ?? 'Render failed.')),
          );
        } else {
          setState(() => _jobStatus = st);
        }
      } catch (_) {
        // Keep polling gracefully on transient network hiccups
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        backgroundColor: Colors.white,
        elevation: 0,
        title: const Row(
          children: [
            Icon(Icons.auto_stories_rounded, color: Color(0xFFEA580C)),
            SizedBox(width: 10),
            Text(
              'V Stories',
              style: TextStyle(fontWeight: FontWeight.w800, color: Color(0xFF0F172A)),
            ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'Settings & API Keys',
            onPressed: _openSettings,
            icon: const Icon(Icons.settings_outlined, color: Color(0xFF334155)),
          ),
          const SizedBox(width: 6),
        ],
      ),
      body: switch (_stage) {
        _AppStage.create => CreateStoryScreen(
            config: _config,
            initialStory: _lastStory,
            onOpenSettings: _openSettings,
            onGenerate: _startVideoJob,
          ),
        _AppStage.rendering => RenderingScreen(
            status: _jobStatus!,
            onCancel: () {
              _pollTimer?.cancel();
              setState(() => _stage = _AppStage.create);
            },
          ),
        _AppStage.ready => VideoReadyScreen(
            title: _jobStatus?.title ?? 'V Stories 1080p Video',
            downloadUrl: ApiService.fullDownloadUrl(_config, _jobStatus!.videoUrl!),
            onEditStory: () => setState(() => _stage = _AppStage.create),
          ),
      },
    );
  }
}

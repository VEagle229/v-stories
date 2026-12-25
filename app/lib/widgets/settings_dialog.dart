import 'package:flutter/material.dart';
import '../models/app_models.dart';
import '../services/api_service.dart';

class SettingsDialog extends StatefulWidget {
  final ApiConfig initialConfig;

  const SettingsDialog({super.key, required this.initialConfig});

  @override
  State<SettingsDialog> createState() => _SettingsDialogState();
}

class _SettingsDialogState extends State<SettingsDialog> {
  late final TextEditingController _backendCtrl;
  late final TextEditingController _gemini1Ctrl;
  late final TextEditingController _gemini2Ctrl;
  late final TextEditingController _groqCtrl;
  late final TextEditingController _openRouterCtrl;
  late final TextEditingController _cfAccountCtrl;
  late final TextEditingController _cfTokenCtrl;
  late final TextEditingController _nvidiaCtrl;
  late final TextEditingController _freesoundCtrl;
  late final TextEditingController _pixabayCtrl;

  bool _testing = false;
  String? _testMessage;

  @override
  void initState() {
    super.initState();
    final c = widget.initialConfig;
    _backendCtrl = TextEditingController(text: c.backendUrl);
    _gemini1Ctrl = TextEditingController(text: c.geminiKey1);
    _gemini2Ctrl = TextEditingController(text: c.geminiKey2);
    _groqCtrl = TextEditingController(text: c.groqKey);
    _openRouterCtrl = TextEditingController(text: c.openrouterKey);
    _cfAccountCtrl = TextEditingController(text: c.cloudflareAccountId);
    _cfTokenCtrl = TextEditingController(text: c.cloudflareApiToken);
    _nvidiaCtrl = TextEditingController(text: c.nvidiaNimKey);
    _freesoundCtrl = TextEditingController(text: c.freesoundKey);
    _pixabayCtrl = TextEditingController(text: c.pixabayKey);
  }

  @override
  void dispose() {
    _backendCtrl.dispose();
    _gemini1Ctrl.dispose();
    _gemini2Ctrl.dispose();
    _groqCtrl.dispose();
    _openRouterCtrl.dispose();
    _cfAccountCtrl.dispose();
    _cfTokenCtrl.dispose();
    _nvidiaCtrl.dispose();
    _freesoundCtrl.dispose();
    _pixabayCtrl.dispose();
    super.dispose();
  }

  Future<void> _testBackend() async {
    setState(() {
      _testing = true;
      _testMessage = null;
    });
    final ok = await ApiService.checkHealth(_backendCtrl.text);
    if (!mounted) return;
    setState(() {
      _testing = false;
      _testMessage = ok
          ? 'Cloud Backend Connected!'
          : 'Backend connect nahi hua. Hugging Face Space URL check karo.';
    });
  }

  Widget _field(String label, TextEditingController ctrl, {String? hint, bool obscure = false}) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: TextField(
        controller: ctrl,
        obscureText: obscure,
        decoration: InputDecoration(
          labelText: label,
          hintText: hint,
          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
          isDense: true,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('V Stories — 1-Time Setup'),
      content: SizedBox(
        width: 500,
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'Sirf ek baar save karo — saari keys tumhare device par hi safe rahengi.',
                style: TextStyle(fontSize: 13, color: Colors.black54),
              ),
              const SizedBox(height: 14),
              _field(
                'Hugging Face Backend URL',
                _backendCtrl,
                hint: 'https://yourname-v-stories.hf.space',
              ),
              Row(
                children: [
                  OutlinedButton.icon(
                    onPressed: _testing ? null : _testBackend,
                    icon: const Icon(Icons.cloud_done_outlined, size: 18),
                    label: Text(_testing ? 'Checking...' : 'Test Connection'),
                  ),
                  const SizedBox(width: 10),
                  if (_testMessage != null)
                    Expanded(
                      child: Text(
                        _testMessage!,
                        style: TextStyle(
                          fontSize: 12,
                          color: _testMessage!.contains('Connected')
                              ? Colors.green.shade700
                              : Colors.red.shade700,
                        ),
                      ),
                    ),
                ],
              ),
              const SizedBox(height: 16),
              const Text('Story Director AI (Failover)', style: TextStyle(fontWeight: FontWeight.bold)),
              const SizedBox(height: 8),
              _field('Gemini API Key 1 (Primary)', _gemini1Ctrl, obscure: true),
              _field('Gemini API Key 2 (2x Limit)', _gemini2Ctrl, obscure: true),
              _field('Groq API Key (Backup 1)', _groqCtrl, obscure: true),
              _field('OpenRouter API Key (Backup 2)', _openRouterCtrl, obscure: true),
              const SizedBox(height: 8),
              const Text('HD Images & Characters (Failover)', style: TextStyle(fontWeight: FontWeight.bold)),
              const SizedBox(height: 8),
              _field('Cloudflare Account ID', _cfAccountCtrl),
              _field('Cloudflare Workers AI Token', _cfTokenCtrl, obscure: true),
              _field('NVIDIA NIM API Key (Backup)', _nvidiaCtrl, obscure: true),
              const SizedBox(height: 8),
              const Text('BGM & Sound Effects (Optional)', style: TextStyle(fontWeight: FontWeight.bold)),
              const SizedBox(height: 8),
              _field('Freesound API Key', _freesoundCtrl, obscure: true),
              _field('Pixabay API Key', _pixabayCtrl, obscure: true),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: () async {
            final cfg = ApiConfig(
              backendUrl: _backendCtrl.text,
              geminiKey1: _gemini1Ctrl.text,
              geminiKey2: _gemini2Ctrl.text,
              groqKey: _groqCtrl.text,
              openrouterKey: _openRouterCtrl.text,
              cloudflareAccountId: _cfAccountCtrl.text,
              cloudflareApiToken: _cfTokenCtrl.text,
              nvidiaNimKey: _nvidiaCtrl.text,
              freesoundKey: _freesoundCtrl.text,
              pixabayKey: _pixabayCtrl.text,
            );
            await cfg.save();
            if (!context.mounted) return;
            Navigator.of(context).pop(cfg);
          },
          child: const Text('Save Keys'),
        ),
      ],
    );
  }
}

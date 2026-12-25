import 'package:flutter/material.dart';
import '../models/app_models.dart';

class RenderingScreen extends StatelessWidget {
  final JobStatus status;
  final VoidCallback onCancel;

  const RenderingScreen({
    super.key,
    required this.status,
    required this.onCancel,
  });

  static const List<String> _steps = [
    'Script, Scenes & Character Bible',
    'HD Backgrounds & 2D Character Cutouts',
    'Hindi Voices, SFX & Auto-Ducked BGM',
    'Lip-Sync, Eye-Blink & Camera Motion',
    '1080p MP4 Cloud Export',
  ];

  @override
  Widget build(BuildContext context) {
    final pct = status.progress.clamp(0, 100);
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 520),
          child: Container(
            padding: const EdgeInsets.all(24),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(24),
              boxShadow: [
                BoxShadow(
                  color: Colors.black.withOpacity(0.05),
                  blurRadius: 24,
                  offset: const Offset(0, 8),
                ),
              ],
            ),
            child: Column(
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                  decoration: BoxDecoration(
                    color: const Color(0xFFECFDF5),
                    borderRadius: BorderRadius.circular(999),
                  ),
                  child: const Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(Icons.shield_outlined, size: 16, color: Color(0xFF059669)),
                      SizedBox(width: 6),
                      Text(
                        'Phone Safe — Rendering in Cloud',
                        style: TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w700,
                          color: Color(0xFF065F46),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 24),
                SizedBox(
                  width: 132,
                  height: 132,
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      CircularProgressIndicator(
                        value: pct / 100.0,
                        strokeWidth: 10,
                        backgroundColor: const Color(0xFFF1F5F9),
                        color: const Color(0xFFEA580C),
                      ),
                      Center(
                        child: Text(
                          '$pct%',
                          style: const TextStyle(
                            fontSize: 28,
                            fontWeight: FontWeight.w800,
                            color: Color(0xFF0F172A),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 18),
                Text(
                  status.message,
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                    color: Color(0xFF334155),
                  ),
                ),
                const SizedBox(height: 22),
                ...List.generate(_steps.length, (idx) {
                  final done = status.stepIndex > idx;
                  final active = status.stepIndex == idx;
                  return Padding(
                    padding: const EdgeInsets.symmetric(vertical: 6),
                    child: Row(
                      children: [
                        Icon(
                          done
                              ? Icons.check_circle
                              : active
                                  ? Icons.radio_button_checked
                                  : Icons.radio_button_unchecked,
                          size: 20,
                          color: done
                              ? const Color(0xFF16A34A)
                              : active
                                  ? const Color(0xFFEA580C)
                                  : const Color(0xFFCBD5E1),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Text(
                            _steps[idx],
                            style: TextStyle(
                              fontSize: 13,
                              fontWeight: active || done ? FontWeight.w700 : FontWeight.w500,
                              color: active || done
                                  ? const Color(0xFF0F172A)
                                  : const Color(0xFF94A3B8),
                            ),
                          ),
                        ),
                      ],
                    ),
                  );
                }),
                const SizedBox(height: 18),
                TextButton(
                  onPressed: onCancel,
                  child: const Text('Back to Story'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

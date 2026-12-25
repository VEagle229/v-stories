import 'package:flutter/material.dart';
import '../models/app_models.dart';
import '../services/api_service.dart';

class CreateStoryScreen extends StatefulWidget {
  final ApiConfig config;
  final String initialStory;
  final VoidCallback onOpenSettings;
  final void Function(String storyText, String styleId, String customStyle) onGenerate;

  const CreateStoryScreen({
    super.key,
    required this.config,
    required this.initialStory,
    required this.onOpenSettings,
    required this.onGenerate,
  });

  @override
  State<CreateStoryScreen> createState() => _CreateStoryScreenState();
}

class _CreateStoryScreenState extends State<CreateStoryScreen> {
  late final TextEditingController _storyCtrl;
  final TextEditingController _customStyleCtrl = TextEditingController();
  String _selectedStyle = 'v_stories_village_hd';
  bool _improving = false;

  @override
  void initState() {
    super.initState();
    _storyCtrl = TextEditingController(text: widget.initialStory);
  }

  @override
  void dispose() {
    _storyCtrl.dispose();
    _customStyleCtrl.dispose();
    super.dispose();
  }

  Future<void> _improveWithAi() async {
    if (!widget.config.isReady) {
      widget.onOpenSettings();
      return;
    }
    final text = _storyCtrl.text.trim();
    if (text.length < 10) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Pehle thodi si kahani likho ya paste karo.')),
      );
      return;
    }
    setState(() => _improving = true);
    try {
      final improved = await ApiService.improveStory(
        config: widget.config,
        storyText: text,
      );
      if (!mounted) return;
      _storyCtrl.text = improved;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Kahani AI se polish ho gayi!')),
      );
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('AI Improve error: $e')),
      );
    } finally {
      if (mounted) setState(() => _improving = false);
    }
  }

  void _handleGenerate() {
    if (!widget.config.isReady) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Pehle Settings (⚙️) mein Backend URL aur API keys save karo.')),
      );
      widget.onOpenSettings();
      return;
    }
    final text = _storyCtrl.text.trim();
    if (text.length < 15) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Apni Hindi kahani paste karo (kam se kam 2-3 line).')),
      );
      return;
    }
    widget.onGenerate(text, _selectedStyle, _customStyleCtrl.text.trim());
  }

  Widget _buildStyleCard(StyleOption opt, bool isSelected) {
    final colors = {
      'v_stories_village_hd': const [Color(0xFF15803D), Color(0xFF16A34A)],
      'dream_toon_royal': const [Color(0xFFB45309), Color(0xFFD97706)],
      'custom': const [Color(0xFF4338CA), Color(0xFF6366F1)],
    }[opt.id]!;

    return InkWell(
      onTap: () => setState(() => _selectedStyle = opt.id),
      borderRadius: BorderRadius.circular(16),
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 180),
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(16),
          gradient: isSelected
              ? LinearGradient(colors: colors, begin: Alignment.topLeft, end: Alignment.bottomRight)
              : null,
          color: isSelected ? null : Colors.white,
          border: Border.all(
            color: isSelected ? colors.first : const Color(0xFFE2E8F0),
            width: isSelected ? 2 : 1.2,
          ),
          boxShadow: isSelected
              ? [BoxShadow(color: colors.first.withOpacity(0.25), blurRadius: 12, offset: const Offset(0, 4))]
              : null,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                  decoration: BoxDecoration(
                    color: isSelected ? Colors.white24 : const Color(0xFFF1F5F9),
                    borderRadius: BorderRadius.circular(999),
                  ),
                  child: Text(
                    opt.tag,
                    style: TextStyle(
                      fontSize: 10,
                      fontWeight: FontWeight.w700,
                      color: isSelected ? Colors.white : const Color(0xFF475569),
                    ),
                  ),
                ),
                if (isSelected)
                  const Icon(Icons.check_circle, color: Colors.white, size: 18),
              ],
            ),
            const SizedBox(height: 10),
            Text(
              opt.title,
              style: TextStyle(
                fontWeight: FontWeight.w700,
                fontSize: 14,
                color: isSelected ? Colors.white : const Color(0xFF0F172A),
              ),
            ),
            const SizedBox(height: 4),
            Text(
              opt.subtitle,
              style: TextStyle(
                fontSize: 12,
                color: isSelected ? Colors.white70 : const Color(0xFF64748B),
              ),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final isWide = constraints.maxWidth >= 760;

        final storySection = Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text(
                  'Apni Hindi Kahani Likho / Paste Karo',
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
                ),
                TextButton.icon(
                  onPressed: _improving ? null : _improveWithAi,
                  icon: _improving
                      ? const SizedBox(
                          width: 14,
                          height: 14,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.auto_awesome, size: 16),
                  label: Text(_improving ? 'Polishing...' : 'AI Improve'),
                ),
              ],
            ),
            const SizedBox(height: 8),
            TextField(
              controller: _storyCtrl,
              maxLines: isWide ? 12 : 8,
              decoration: InputDecoration(
                hintText:
                    'Ek sundar se gaon mein Ramu naam ka ek imaandar kisan rehta tha...',
                filled: true,
                fillColor: Colors.white,
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(16),
                  borderSide: const BorderSide(color: Color(0xFFE2E8F0)),
                ),
                enabledBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(16),
                  borderSide: const BorderSide(color: Color(0xFFE2E8F0)),
                ),
              ),
            ),
          ],
        );

        final styleSection = Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Visual Style Chuno',
              style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 10),
            GridView.builder(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: StyleOption.defaults.length,
              gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: isWide ? 1 : 3,
                crossAxisSpacing: 10,
                mainAxisSpacing: 10,
                childAspectRatio: isWide ? 2.7 : 0.92,
              ),
              itemBuilder: (_, idx) {
                final opt = StyleOption.defaults[idx];
                return _buildStyleCard(opt, _selectedStyle == opt.id);
              },
            ),
            if (_selectedStyle == 'custom') ...[
              const SizedBox(height: 12),
              TextField(
                controller: _customStyleCtrl,
                decoration: InputDecoration(
                  labelText: 'Custom Art Style Describe Karo',
                  hintText: 'e.g., Snow mountains village with warm lantern lighting',
                  filled: true,
                  fillColor: Colors.white,
                  border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
                ),
              ),
            ],
            const SizedBox(height: 20),
            SizedBox(
              width: double.infinity,
              height: 54,
              child: FilledButton.icon(
                onPressed: _handleGenerate,
                style: FilledButton.styleFrom(
                  backgroundColor: const Color(0xFFEA580C),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                ),
                icon: const Icon(Icons.movie_creation_outlined),
                label: const Text(
                  'Generate 1080p Video',
                  style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                ),
              ),
            ),
          ],
        );

        return SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 1080),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (!widget.config.isReady)
                    Container(
                      margin: const EdgeInsets.only(bottom: 16),
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                        color: const Color(0xFFFFF7ED),
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(color: const Color(0xFFFDBA74)),
                      ),
                      child: Row(
                        children: [
                          const Icon(Icons.settings_suggest, color: Color(0xFFC2410C)),
                          const SizedBox(width: 12),
                          const Expanded(
                            child: Text(
                              'Pehli baar setup: Upar ⚙️ icon dabakar apna Cloud Backend URL aur API keys save karo.',
                              style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                            ),
                          ),
                          TextButton(
                            onPressed: widget.onOpenSettings,
                            child: const Text('Setup Now'),
                          ),
                        ],
                      ),
                    ),
                  if (isWide)
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Expanded(flex: 6, child: storySection),
                        const SizedBox(width: 24),
                        Expanded(flex: 4, child: styleSection),
                      ],
                    )
                  else ...[
                    storySection,
                    const SizedBox(height: 20),
                    styleSection,
                  ],
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}

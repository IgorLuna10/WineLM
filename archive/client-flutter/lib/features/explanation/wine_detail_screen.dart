import 'package:flutter/cupertino.dart';
import '../../core/api/wine_api_client.dart';
import '../../core/models/wine_models.dart';

class WineDetailScreen extends StatefulWidget {
  final FinalResponse response;

  const WineDetailScreen({super.key, required this.response});

  @override
  State<WineDetailScreen> createState() => _WineDetailScreenState();
}

class _WineDetailScreenState extends State<WineDetailScreen> {
  bool _isSavingToCellar = false;
  bool _savedToCellar = false;

  Future<void> _saveToCellar() async {
    setState(() => _isSavingToCellar = true);
    try {
      final summary = widget.response.summary;
      await WineApiClient.addCellarBottle({
        'canonical_producer': summary.headline,
        'canonical_wine_name': summary.headline,
        'vintage': summary.vintage,
        'appellation': summary.appellation,
        'wine_type': summary.wineType,
        'bottle_count': 1,
        'drink_window': widget.response.drinkingGuide?.drinkWindow.windowYears,
        'user_notes': 'Scanned via WineLM iOS',
      });
      setState(() => _savedToCellar = true);
      if (!mounted) return;
      showCupertinoDialog(
        context: context,
        builder: (ctx) => CupertinoAlertDialog(
          title: const Text('Saved to Cellar'),
          content: const Text('This bottle is now stored in your backend cellar inventory.'),
          actions: [
            CupertinoDialogAction(
              child: const Text('OK'),
              onPressed: () => Navigator.of(ctx).pop(),
            ),
          ],
        ),
      );
    } catch (e) {
      if (!mounted) return;
      showCupertinoDialog(
        context: context,
        builder: (ctx) => CupertinoAlertDialog(
          title: const Text('Cellar Save Failed'),
          content: Text('Could not save to backend: $e'),
          actions: [
            CupertinoDialogAction(
              child: const Text('OK'),
              onPressed: () => Navigator.of(ctx).pop(),
            ),
          ],
        ),
      );
    } finally {
      if (mounted) setState(() => _isSavingToCellar = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final summary = widget.response.summary;
    final guide = widget.response.drinkingGuide;
    final notes = widget.response.tastingNotes;
    final pairings = widget.response.foodPairings;
    final advice = widget.response.captureAdvice;

    final isDark = CupertinoTheme.of(context).brightness == Brightness.dark;
    final cardColor = isDark ? const Color(0xFF201D1D) : CupertinoColors.white;

    Color badgeColor;
    String badgeText;
    if (summary.tier == 'identified_wine') {
      badgeColor = const Color(0xFF059669);
      badgeText = 'Exact Wine Matched';
    } else if (summary.tier == 'identified_style') {
      badgeColor = const Color(0xFFD97706);
      badgeText = 'Appellation & Style Matched';
    } else {
      badgeColor = const Color(0xFF6B7280);
      badgeText = 'Unidentified Label';
    }

    return CupertinoPageScaffold(
      navigationBar: CupertinoNavigationBar(
        middle: const Text('Wine Analysis'),
        trailing: CupertinoButton(
          padding: EdgeInsets.zero,
          onPressed: _isSavingToCellar || _savedToCellar ? null : _saveToCellar,
          child: _isSavingToCellar
              ? const CupertinoActivityIndicator()
              : Icon(
                  _savedToCellar ? CupertinoIcons.check_mark_circled_solid : CupertinoIcons.bookmark,
                  color: _savedToCellar ? const Color(0xFF059669) : const Color(0xFF881337),
                ),
        ),
      ),
      child: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            // Capture Advice banner (if second photo needed)
            if (advice.needsSecondPhoto) ...[
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: const Color(0xFFEFF6FF),
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: const Color(0xFF93C5FD)),
                ),
                child: Row(
                  children: [
                    const Icon(CupertinoIcons.info_circle_fill, color: Color(0xFF2563EB)),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        advice.userPromptMessage ?? 'Tip: Snapping the back label improves confidence.',
                        style: const TextStyle(fontSize: 12, color: Color(0xFF1E40AF)),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),
            ],

            // Headline Card
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: cardColor,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: isDark ? const Color(0xFF2C2828) : const Color(0xFFE7E2DF)),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    decoration: BoxDecoration(
                      color: badgeColor.withValues(alpha: 0.12),
                      borderRadius: BorderRadius.circular(6),
                    ),
                    child: Text(
                      badgeText,
                      style: TextStyle(color: badgeColor, fontSize: 11, fontWeight: FontWeight.bold),
                    ),
                  ),
                  const SizedBox(height: 10),
                  Text(
                    summary.headline,
                    style: const TextStyle(fontSize: 20, fontWeight: FontWeight.bold, fontFamily: 'serif'),
                  ),
                  if (summary.appellation != null || summary.vintage != null) ...[
                    const SizedBox(height: 4),
                    Text(
                      [
                        if (summary.vintage != null) 'Vintage ${summary.vintage}',
                        if (summary.appellation != null) summary.appellation,
                        if (summary.country != null) summary.country,
                      ].join(' • '),
                      style: const TextStyle(color: CupertinoColors.systemGrey, fontSize: 13),
                    ),
                  ],
                  if (summary.grapes.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    Wrap(
                      spacing: 6,
                      children: summary.grapes.map((g) {
                        return Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                          decoration: BoxDecoration(
                            color: isDark ? const Color(0xFF2E2A2A) : const Color(0xFFF3EFEA),
                            borderRadius: BorderRadius.circular(12),
                          ),
                          child: Text(g, style: const TextStyle(fontSize: 11)),
                        );
                      }).toList(),
                    ),
                  ],
                ],
              ),
            ),

            const SizedBox(height: 16),

            // Drinking Guide
            if (guide != null) ...[
              const _SectionTitle(title: 'Serving & Drinking Guide'),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: cardColor,
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: isDark ? const Color(0xFF2C2828) : const Color(0xFFE7E2DF)),
                ),
                child: Column(
                  children: [
                    _GuideRow(
                      icon: CupertinoIcons.thermometer,
                      label: 'Serving Temp',
                      value: '${guide.temperature.displayC} (${guide.temperature.displayF})',
                    ),
                    Container(margin: const EdgeInsets.symmetric(vertical: 8), height: 0.5, color: CupertinoColors.systemGrey4),
                    _GuideRow(
                      icon: CupertinoIcons.wind,
                      label: 'Decanting',
                      value: guide.decanting.recommended
                          ? 'Recommended (${guide.decanting.durationMinutes ?? 30} min)'
                          : 'Not required',
                    ),
                    Container(margin: const EdgeInsets.symmetric(vertical: 8), height: 0.5, color: CupertinoColors.systemGrey4),
                    _GuideRow(
                      icon: CupertinoIcons.calendar,
                      label: 'Drink Window',
                      value: guide.drinkWindow.windowYears ?? 'Ready now',
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
            ],

            // Tasting Notes
            if (notes != null) ...[
              const _SectionTitle(title: 'Grounded Tasting Profile'),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: cardColor,
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: isDark ? const Color(0xFF2C2828) : const Color(0xFFE7E2DF)),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _StructureSlider(label: 'Acidity', score: notes.structure.acidity),
                    if (notes.structure.tannin != null)
                      _StructureSlider(label: 'Tannins', score: notes.structure.tannin!),
                    _StructureSlider(label: 'Body', score: notes.structure.body),
                    const SizedBox(height: 12),
                    Text(
                      notes.narrative,
                      style: const TextStyle(fontSize: 13, height: 1.4),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
            ],

            // Food Pairings
            if (pairings != null && pairings.recommended.isNotEmpty) ...[
              const _SectionTitle(title: 'Enological Food Pairings'),
              ...pairings.recommended.map((dp) {
                return Container(
                  margin: const EdgeInsets.only(bottom: 8),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: cardColor,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: isDark ? const Color(0xFF2C2828) : const Color(0xFFE7E2DF)),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(dp.dish, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
                      const SizedBox(height: 2),
                      Text(dp.whyItWorks, style: const TextStyle(fontSize: 12, color: CupertinoColors.systemGrey)),
                    ],
                  ),
                );
              }),
            ],
          ],
        ),
      ),
    );
  }
}

class _SectionTitle extends StatelessWidget {
  final String title;
  const _SectionTitle({required this.title});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8, left: 4),
      child: Text(
        title,
        style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15, fontFamily: 'serif'),
      ),
    );
  }
}

class _GuideRow extends StatelessWidget {
  final IconData icon;
  final String label;
  final String value;

  const _GuideRow({required this.icon, required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Icon(icon, size: 18, color: const Color(0xFF881337)),
        const SizedBox(width: 10),
        Text(label, style: const TextStyle(fontSize: 13, color: CupertinoColors.systemGrey)),
        const Spacer(),
        Text(value, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
      ],
    );
  }
}

class _StructureSlider extends StatelessWidget {
  final String label;
  final int score;

  const _StructureSlider({required this.label, required this.score});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        children: [
          SizedBox(width: 70, child: Text(label, style: const TextStyle(fontSize: 12))),
          Expanded(
            child: Row(
              children: List.generate(5, (index) {
                final active = index < score;
                return Expanded(
                  child: Container(
                    height: 6,
                    margin: const EdgeInsets.symmetric(horizontal: 2),
                    decoration: BoxDecoration(
                      color: active ? const Color(0xFF881337) : CupertinoColors.systemGrey4,
                      borderRadius: BorderRadius.circular(3),
                    ),
                  ),
                );
              }),
            ),
          ),
          const SizedBox(width: 8),
          Text('$score/5', style: const TextStyle(fontSize: 11, color: CupertinoColors.systemGrey)),
        ],
      ),
    );
  }
}

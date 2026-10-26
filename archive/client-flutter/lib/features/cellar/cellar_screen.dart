import 'package:flutter/cupertino.dart';
import '../../core/api/wine_api_client.dart';
import '../../core/models/wine_models.dart';

class CellarScreen extends StatefulWidget {
  const CellarScreen({super.key});

  @override
  State<CellarScreen> createState() => _CellarScreenState();
}

class _CellarScreenState extends State<CellarScreen> {
  List<CellarBottle> _bottles = [];
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadCellar();
  }

  Future<void> _loadCellar() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final list = await WineApiClient.getCellar();
      if (mounted) {
        setState(() {
          _bottles = list;
          _isLoading = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = 'Could not load cellar from backend: $e';
          _isLoading = false;
        });
      }
    }
  }

  Future<void> _deleteBottle(String id) async {
    try {
      await WineApiClient.deleteCellarBottle(id);
      _loadCellar();
    } catch (e) {
      if (!mounted) return;
      showCupertinoDialog(
        context: context,
        builder: (ctx) => CupertinoAlertDialog(
          title: const Text('Error Deleting Bottle'),
          content: Text('$e'),
          actions: [
            CupertinoDialogAction(
              child: const Text('OK'),
              onPressed: () => Navigator.of(ctx).pop(),
            ),
          ],
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final isDark = CupertinoTheme.of(context).brightness == Brightness.dark;
    final bgColor = isDark ? const Color(0xFF141212) : const Color(0xFFF9F7F5);
    final cardColor = isDark ? const Color(0xFF201D1D) : CupertinoColors.white;

    return CupertinoPageScaffold(
      backgroundColor: bgColor,
      navigationBar: CupertinoNavigationBar(
        middle: const Text('My Cellar', style: TextStyle(fontFamily: 'serif', fontWeight: FontWeight.bold)),
        trailing: CupertinoButton(
          padding: EdgeInsets.zero,
          onPressed: _loadCellar,
          child: const Icon(CupertinoIcons.arrow_clockwise, color: Color(0xFF881337)),
        ),
      ),
      child: SafeArea(
        child: _isLoading
            ? const Center(child: CupertinoActivityIndicator())
            : _error != null
                ? Center(
                    child: Padding(
                      padding: const EdgeInsets.all(24),
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          const Icon(CupertinoIcons.exclamationmark_circle, color: Color(0xFFD97706), size: 40),
                          const SizedBox(height: 12),
                          Text(_error!, textAlign: TextAlign.center, style: const TextStyle(fontSize: 13)),
                          const SizedBox(height: 16),
                          CupertinoButton(
                            color: const Color(0xFF881337),
                            onPressed: _loadCellar,
                            child: const Text('Retry'),
                          ),
                        ],
                      ),
                    ),
                  )
                : _bottles.isEmpty
                    ? const Center(
                        child: Column(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Icon(CupertinoIcons.archivebox, size: 50, color: CupertinoColors.systemGrey3),
                            SizedBox(height: 12),
                            Text(
                              'Your backend cellar is empty.',
                              style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
                            ),
                            SizedBox(height: 4),
                            Text(
                              'Scan a wine bottle and tap the bookmark to save it here.',
                              style: TextStyle(fontSize: 12, color: CupertinoColors.systemGrey),
                            ),
                          ],
                        ),
                      )
                    : ListView.builder(
                        padding: const EdgeInsets.all(16),
                        itemCount: _bottles.length,
                        itemBuilder: (ctx, idx) {
                          final b = _bottles[idx];
                          return Container(
                            margin: const EdgeInsets.only(bottom: 12),
                            padding: const EdgeInsets.all(14),
                            decoration: BoxDecoration(
                              color: cardColor,
                              borderRadius: BorderRadius.circular(16),
                              border: Border.all(
                                color: isDark ? const Color(0xFF2C2828) : const Color(0xFFE7E2DF),
                              ),
                            ),
                            child: Row(
                              children: [
                                Container(
                                  width: 44,
                                  height: 44,
                                  decoration: BoxDecoration(
                                    color: const Color(0xFF881337).withValues(alpha: 0.12),
                                    borderRadius: BorderRadius.circular(10),
                                  ),
                                  child: Center(
                                    child: Text(
                                      '${b.bottleCount}x',
                                      style: const TextStyle(
                                        color: Color(0xFF881337),
                                        fontWeight: FontWeight.bold,
                                        fontSize: 14,
                                      ),
                                    ),
                                  ),
                                ),
                                const SizedBox(width: 14),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        b.canonicalWineName,
                                        style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                                      ),
                                      const SizedBox(height: 2),
                                      Text(
                                        [
                                          if (b.vintage != null) 'Vintage ${b.vintage}',
                                          if (b.appellation != null) b.appellation,
                                        ].join(' • '),
                                        style: const TextStyle(color: CupertinoColors.systemGrey, fontSize: 12),
                                      ),
                                      if (b.drinkWindow != null) ...[
                                        const SizedBox(height: 4),
                                        Text(
                                          'Peak: ${b.drinkWindow}',
                                          style: const TextStyle(color: Color(0xFF059669), fontSize: 11),
                                        ),
                                      ],
                                    ],
                                  ),
                                ),
                                CupertinoButton(
                                  padding: EdgeInsets.zero,
                                  onPressed: () => _deleteBottle(b.id),
                                  child: const Icon(CupertinoIcons.trash, color: CupertinoColors.systemRed, size: 20),
                                ),
                              ],
                            ),
                          );
                        },
                      ),
      ),
    );
  }
}

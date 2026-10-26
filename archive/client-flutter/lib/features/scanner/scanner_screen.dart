import 'package:flutter/cupertino.dart';
import 'package:image_picker/image_picker.dart';
import '../../core/api/wine_api_client.dart';
import '../explanation/wine_detail_screen.dart';

class ScannerScreen extends StatefulWidget {
  const ScannerScreen({super.key});

  @override
  State<ScannerScreen> createState() => _ScannerScreenState();
}

class _ScannerScreenState extends State<ScannerScreen> {
  final ImagePicker _picker = ImagePicker();
  XFile? _frontImage;
  XFile? _backImage;
  bool _isLoading = false;
  String? _errorMessage;

  Future<void> _pickImage({required bool isFront, required ImageSource source}) async {
    try {
      final XFile? image = await _picker.pickImage(
        source: source,
        maxWidth: 1600,
        maxHeight: 2000,
        imageQuality: 88,
      );
      if (image != null) {
        setState(() {
          if (isFront) {
            _frontImage = image;
          } else {
            _backImage = image;
          }
          _errorMessage = null;
        });
      }
    } catch (e) {
      setState(() {
        _errorMessage = 'Could not select photo: $e';
      });
    }
  }

  Future<void> _analyze() async {
    final images = <XFile>[];
    if (_frontImage != null) images.add(_frontImage!);
    if (_backImage != null) images.add(_backImage!);

    if (images.isEmpty) {
      setState(() => _errorMessage = 'Please take or choose at least one photo of the wine bottle.');
      return;
    }

    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    try {
      final result = await WineApiClient.explainWine(images);
      if (!mounted) return;
      Navigator.of(context).push(
        CupertinoPageRoute(
          builder: (_) => WineDetailScreen(response: result),
        ),
      );
    } catch (e) {
      setState(() {
        _errorMessage = 'Backend connection note: $e\n(Make sure FastAPI backend is running on port 8000)';
      });
    } finally {
      if (mounted) {
        setState(() => _isLoading = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final isDark = CupertinoTheme.of(context).brightness == Brightness.dark;
    final bgColor = isDark ? const Color(0xFF141212) : const Color(0xFFF9F7F5);
    final cardColor = isDark ? const Color(0xFF201D1D) : CupertinoColors.white;

    return CupertinoPageScaffold(
      backgroundColor: bgColor,
      navigationBar: const CupertinoNavigationBar(
        middle: Text(
          'WineLM Ingestion',
          style: TextStyle(fontWeight: FontWeight.w600, fontFamily: 'serif'),
        ),
      ),
      child: SafeArea(
        child: ListView(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 20),
          children: [
            // Headline & Zero-Hallucination Tagline
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: cardColor,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(
                  color: isDark ? const Color(0xFF2C2828) : const Color(0xFFE7E2DF),
                ),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.all(8),
                        decoration: BoxDecoration(
                          color: const Color(0xFF881337).withValues(alpha: 0.12),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: const Icon(CupertinoIcons.camera, color: Color(0xFF881337)),
                      ),
                      const SizedBox(width: 12),
                      const Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Optical Label Scanner',
                              style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                            ),
                            Text(
                              'Zero hallucination • Factual enological index',
                              style: TextStyle(fontSize: 12, color: CupertinoColors.systemGrey),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),

            const SizedBox(height: 16),

            // Error notice banner
            if (_errorMessage != null) ...[
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: const Color(0xFFFFFBEB),
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: const Color(0xFFFCD34D)),
                ),
                child: Row(
                  children: [
                    const Icon(CupertinoIcons.exclamationmark_triangle_fill,
                        color: Color(0xFFD97706), size: 20),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        _errorMessage!,
                        style: const TextStyle(fontSize: 12, color: Color(0xFF92400E)),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
            ],

            // Photo Capture Slots: Front & Back
            Row(
              children: [
                Expanded(
                  child: _PhotoCard(
                    title: 'Front Label',
                    subtitle: 'Producer & AOC',
                    image: _frontImage,
                    onCamera: () => _pickImage(isFront: true, source: ImageSource.camera),
                    onGallery: () => _pickImage(isFront: true, source: ImageSource.gallery),
                    onClear: () => setState(() => _frontImage = null),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _PhotoCard(
                    title: 'Back Label',
                    subtitle: 'Barcode & ABV',
                    image: _backImage,
                    onCamera: () => _pickImage(isFront: false, source: ImageSource.camera),
                    onGallery: () => _pickImage(isFront: false, source: ImageSource.gallery),
                    onClear: () => setState(() => _backImage = null),
                  ),
                ),
              ],
            ),

            const SizedBox(height: 24),

            // Ingestion Button
            SizedBox(
              width: double.infinity,
              height: 52,
              child: CupertinoButton(
                color: const Color(0xFF881337), // Classic French Burgundy
                borderRadius: BorderRadius.circular(14),
                onPressed: _isLoading ? null : _analyze,
                child: _isLoading
                    ? const CupertinoActivityIndicator(color: CupertinoColors.white)
                    : const Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(CupertinoIcons.sparkles, color: CupertinoColors.white, size: 20),
                          SizedBox(width: 8),
                          Text(
                            'Analyze Bottle Facts',
                            style: TextStyle(
                              color: CupertinoColors.white,
                              fontWeight: FontWeight.w600,
                              fontSize: 16,
                            ),
                          ),
                        ],
                      ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _PhotoCard extends StatelessWidget {
  final String title;
  final String subtitle;
  final XFile? image;
  final VoidCallback onCamera;
  final VoidCallback onGallery;
  final VoidCallback onClear;

  const _PhotoCard({
    required this.title,
    required this.subtitle,
    required this.image,
    required this.onCamera,
    required this.onGallery,
    required this.onClear,
  });

  @override
  Widget build(BuildContext context) {
    final isDark = CupertinoTheme.of(context).brightness == Brightness.dark;
    final cardColor = isDark ? const Color(0xFF201D1D) : CupertinoColors.white;

    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: cardColor,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(
          color: isDark ? const Color(0xFF2C2828) : const Color(0xFFE7E2DF),
        ),
      ),
      child: Column(
        children: [
          Text(title, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
          Text(subtitle, style: const TextStyle(fontSize: 11, color: CupertinoColors.systemGrey)),
          const SizedBox(height: 12),
          Container(
            height: 140,
            width: double.infinity,
            decoration: BoxDecoration(
              color: isDark ? const Color(0xFF141212) : const Color(0xFFF3EFEA),
              borderRadius: BorderRadius.circular(12),
              border: Border.all(
                color: isDark ? const Color(0xFF2C2828) : const Color(0xFFD6CEC7),
                style: BorderStyle.solid,
              ),
            ),
            child: image != null
                ? Stack(
                    children: [
                      Center(
                        child: Text(
                          '📷 ${image!.name}',
                          textAlign: TextAlign.center,
                          style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w500),
                        ),
                      ),
                      Positioned(
                        top: 4,
                        right: 4,
                        child: CupertinoButton(
                          padding: EdgeInsets.zero,
                          onPressed: onClear,
                          child: const Icon(CupertinoIcons.clear_circled_solid,
                              color: CupertinoColors.systemRed, size: 20),
                        ),
                      ),
                    ],
                  )
                : const Center(
                    child: Icon(CupertinoIcons.photo,
                        size: 32, color: CupertinoColors.systemGrey3),
                  ),
          ),
          const SizedBox(height: 12),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceEvenly,
            children: [
              CupertinoButton(
                padding: EdgeInsets.zero,
                onPressed: onCamera,
                child: const Icon(CupertinoIcons.camera, size: 22, color: Color(0xFF881337)),
              ),
              CupertinoButton(
                padding: EdgeInsets.zero,
                onPressed: onGallery,
                child: const Icon(CupertinoIcons.photo_on_rectangle,
                    size: 22, color: Color(0xFF881337)),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

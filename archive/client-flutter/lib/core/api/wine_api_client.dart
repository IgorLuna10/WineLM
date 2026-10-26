import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:image_picker/image_picker.dart';
import '../models/wine_models.dart';

class WineApiClient {
  // Configurable base URL. Default is localhost for dev (or 10.0.2.2 for Android emulator)
  static String baseUrl = 'http://localhost:8000';

  /// Uploads 1 or 2 bottle images to the zero-hallucination backend pipeline
  static Future<FinalResponse> explainWine(
    List<XFile> images, {
    String additionalContext = '',
  }) async {
    final uri = Uri.parse('$baseUrl/api/v1/explain');
    final request = http.MultipartRequest('POST', uri);

    if (additionalContext.isNotEmpty) {
      request.fields['additional_context'] = additionalContext;
    }

    for (final image in images) {
      final bytes = await image.readAsBytes();
      request.files.add(http.MultipartFile.fromBytes(
        'files',
        bytes,
        filename: image.name.isNotEmpty ? image.name : 'bottle.jpg',
      ));
    }

    final streamedResponse = await request.send();
    final response = await http.Response.fromStream(streamedResponse);

    if (response.statusCode != 200) {
      throw Exception(
        'Wine explanation failed (${response.statusCode}): ${response.body}',
      );
    }

    final Map<String, dynamic> data = json.decode(utf8.decode(response.bodyBytes));
    return FinalResponse.fromJson(data);
  }

  /// Retrieves past scans held in backend
  static Future<List<ScanHistoryItem>> getScanHistory() async {
    final response = await http.get(Uri.parse('$baseUrl/api/v1/history'));
    if (response.statusCode == 200) {
      final List<dynamic> list = json.decode(utf8.decode(response.bodyBytes));
      return list.map((e) => ScanHistoryItem.fromJson(e)).toList();
    }
    throw Exception('Failed to load scan history: ${response.statusCode}');
  }

  /// Retrieves user's cellar inventory held in backend
  static Future<List<CellarBottle>> getCellar() async {
    final response = await http.get(Uri.parse('$baseUrl/api/v1/cellar'));
    if (response.statusCode == 200) {
      final List<dynamic> list = json.decode(utf8.decode(response.bodyBytes));
      return list.map((e) => CellarBottle.fromJson(e)).toList();
    }
    throw Exception('Failed to load cellar: ${response.statusCode}');
  }

  /// Adds a bottle to user's cellar held in backend
  static Future<CellarBottle> addCellarBottle(Map<String, dynamic> bottle) async {
    final response = await http.post(
      Uri.parse('$baseUrl/api/v1/cellar'),
      headers: {'Content-Type': 'application/json'},
      body: json.encode(bottle),
    );
    if (response.statusCode == 200) {
      return CellarBottle.fromJson(json.decode(utf8.decode(response.bodyBytes)));
    }
    throw Exception('Failed to add bottle to cellar: ${response.body}');
  }

  /// Removes a bottle from backend cellar
  static Future<bool> deleteCellarBottle(String id) async {
    final response = await http.delete(Uri.parse('$baseUrl/api/v1/cellar/$id'));
    return response.statusCode == 200;
  }

  /// Fast-path barcode lookup directly against backend database
  static Future<Map<String, dynamic>?> checkBarcode(String barcode) async {
    final response = await http.get(Uri.parse('$baseUrl/api/v1/wines/barcode/$barcode'));
    if (response.statusCode == 200) {
      return json.decode(utf8.decode(response.bodyBytes));
    }
    return null;
  }
}

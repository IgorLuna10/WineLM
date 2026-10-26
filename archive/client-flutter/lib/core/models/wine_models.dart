// Pure Dart data classes matching backend Pydantic contracts

class FinalResponse {
  final WineSummary summary;
  final CaptureAdvice captureAdvice;
  final DrinkingGuide? drinkingGuide;
  final TastingNotes? tastingNotes;
  final FoodPairings? foodPairings;
  final List<String> uncertainties;
  final List<TraceabilityEntry> traceabilityLog;

  FinalResponse({
    required this.summary,
    required this.captureAdvice,
    this.drinkingGuide,
    this.tastingNotes,
    this.foodPairings,
    this.uncertainties = const [],
    this.traceabilityLog = const [],
  });

  factory FinalResponse.fromJson(Map<String, dynamic> json) {
    return FinalResponse(
      summary: WineSummary.fromJson(json['summary'] ?? {}),
      captureAdvice: CaptureAdvice.fromJson(json['capture_advice'] ?? {}),
      drinkingGuide: json['drinking_guide'] != null
          ? DrinkingGuide.fromJson(json['drinking_guide'])
          : null,
      tastingNotes: json['tasting_notes'] != null
          ? TastingNotes.fromJson(json['tasting_notes'])
          : null,
      foodPairings: json['food_pairings'] != null
          ? FoodPairings.fromJson(json['food_pairings'])
          : null,
      uncertainties: (json['uncertainties'] as List<dynamic>?)
              ?.map((e) => e.toString())
              .toList() ??
          [],
      traceabilityLog: (json['traceability_log'] as List<dynamic>?)
              ?.map((e) => TraceabilityEntry.fromJson(e))
              .toList() ??
          [],
    );
  }
}

class WineSummary {
  final String headline;
  final String tier;
  final String tierExplanation;
  final String? wineType;
  final int? vintage;
  final String? country;
  final String? region;
  final String? appellation;
  final List<String> grapes;

  WineSummary({
    required this.headline,
    required this.tier,
    required this.tierExplanation,
    this.wineType,
    this.vintage,
    this.country,
    this.region,
    this.appellation,
    this.grapes = const [],
  });

  factory WineSummary.fromJson(Map<String, dynamic> json) {
    return WineSummary(
      headline: json['headline'] ?? 'Unknown Wine',
      tier: json['tier'] ?? 'unidentified',
      tierExplanation: json['tier_explanation'] ?? '',
      wineType: json['wine_type'],
      vintage: json['vintage'],
      country: json['country'],
      region: json['region'],
      appellation: json['appellation'],
      grapes: (json['grapes'] as List<dynamic>?)
              ?.map((e) => e.toString())
              .toList() ??
          [],
    );
  }
}

class CaptureAdvice {
  final bool needsSecondPhoto;
  final String? suggestedLabelType;
  final String? reason;
  final String? userPromptMessage;

  CaptureAdvice({
    this.needsSecondPhoto = false,
    this.suggestedLabelType,
    this.reason,
    this.userPromptMessage,
  });

  factory CaptureAdvice.fromJson(Map<String, dynamic> json) {
    return CaptureAdvice(
      needsSecondPhoto: json['needs_second_photo'] ?? false,
      suggestedLabelType: json['suggested_label_type'],
      reason: json['reason'],
      userPromptMessage: json['user_prompt_message'],
    );
  }
}

class DrinkingGuide {
  final TemperatureRange temperature;
  final String glassType;
  final DecantingAdvice decanting;
  final DrinkWindow drinkWindow;

  DrinkingGuide({
    required this.temperature,
    required this.glassType,
    required this.decanting,
    required this.drinkWindow,
  });

  factory DrinkingGuide.fromJson(Map<String, dynamic> json) {
    return DrinkingGuide(
      temperature: TemperatureRange.fromJson(json['temperature'] ?? {}),
      glassType: json['glass_type'] ?? 'Standard Wine Glass',
      decanting: DecantingAdvice.fromJson(json['decanting'] ?? {}),
      drinkWindow: DrinkWindow.fromJson(json['drink_window'] ?? {}),
    );
  }
}

class TemperatureRange {
  final double minC;
  final double maxC;
  final String displayC;
  final String displayF;

  TemperatureRange({
    required this.minC,
    required this.maxC,
    required this.displayC,
    required this.displayF,
  });

  factory TemperatureRange.fromJson(Map<String, dynamic> json) {
    return TemperatureRange(
      minC: (json['min_c'] as num?)?.toDouble() ?? 14.0,
      maxC: (json['max_c'] as num?)?.toDouble() ?? 16.0,
      displayC: json['display_c'] ?? '14–16°C',
      displayF: json['display_f'] ?? '57–61°F',
    );
  }
}

class DecantingAdvice {
  final bool recommended;
  final int? durationMinutes;
  final String rationale;

  DecantingAdvice({
    required this.recommended,
    this.durationMinutes,
    required this.rationale,
  });

  factory DecantingAdvice.fromJson(Map<String, dynamic> json) {
    return DecantingAdvice(
      recommended: json['recommended'] ?? false,
      durationMinutes: json['duration_minutes'],
      rationale: json['rationale'] ?? '',
    );
  }
}

class DrinkWindow {
  final String status;
  final String? windowYears;
  final String rationale;

  DrinkWindow({
    required this.status,
    this.windowYears,
    required this.rationale,
  });

  factory DrinkWindow.fromJson(Map<String, dynamic> json) {
    return DrinkWindow(
      status: json['status'] ?? 'unspecified',
      windowYears: json['window_years'],
      rationale: json['rationale'] ?? '',
    );
  }
}

class TastingNotes {
  final StructuralProfile structure;
  final List<FlavorDescriptor> primaryNotes;
  final String narrative;

  TastingNotes({
    required this.structure,
    required this.primaryNotes,
    required this.narrative,
  });

  factory TastingNotes.fromJson(Map<String, dynamic> json) {
    return TastingNotes(
      structure: StructuralProfile.fromJson(json['structure'] ?? {}),
      primaryNotes: (json['primary_notes'] as List<dynamic>?)
              ?.map((e) => FlavorDescriptor.fromJson(e))
              .toList() ??
          [],
      narrative: json['narrative'] ?? '',
    );
  }
}

class StructuralProfile {
  final int acidity;
  final int? tannin;
  final int body;
  final int sweetness;

  StructuralProfile({
    required this.acidity,
    this.tannin,
    required this.body,
    required this.sweetness,
  });

  factory StructuralProfile.fromJson(Map<String, dynamic> json) {
    return StructuralProfile(
      acidity: json['acidity'] ?? 3,
      tannin: json['tannin'],
      body: json['body'] ?? 3,
      sweetness: json['sweetness'] ?? 1,
    );
  }
}

class FlavorDescriptor {
  final String descriptor;
  final String sourceFactor;

  FlavorDescriptor({
    required this.descriptor,
    required this.sourceFactor,
  });

  factory FlavorDescriptor.fromJson(Map<String, dynamic> json) {
    return FlavorDescriptor(
      descriptor: json['descriptor'] ?? '',
      sourceFactor: json['source_factor'] ?? 'style_typical',
    );
  }
}

class FoodPairings {
  final List<DishPairing> recommended;
  final List<FoodClash> avoid;

  FoodPairings({
    required this.recommended,
    required this.avoid,
  });

  factory FoodPairings.fromJson(Map<String, dynamic> json) {
    return FoodPairings(
      recommended: (json['recommended'] as List<dynamic>?)
              ?.map((e) => DishPairing.fromJson(e))
              .toList() ??
          [],
      avoid: (json['avoid'] as List<dynamic>?)
              ?.map((e) => FoodClash.fromJson(e))
              .toList() ??
          [],
    );
  }
}

class DishPairing {
  final String dish;
  final String pairingRule;
  final String whyItWorks;

  DishPairing({
    required this.dish,
    required this.pairingRule,
    required this.whyItWorks,
  });

  factory DishPairing.fromJson(Map<String, dynamic> json) {
    return DishPairing(
      dish: json['dish'] ?? '',
      pairingRule: json['pairing_rule'] ?? '',
      whyItWorks: json['why_it_works'] ?? '',
    );
  }
}

class FoodClash {
  final String dishCategory;
  final String conflictReason;

  FoodClash({
    required this.dishCategory,
    required this.conflictReason,
  });

  factory FoodClash.fromJson(Map<String, dynamic> json) {
    return FoodClash(
      dishCategory: json['dish_category'] ?? '',
      conflictReason: json['conflict_reason'] ?? '',
    );
  }
}

class TraceabilityEntry {
  final String claim;
  final String sourceTier;
  final String evidence;

  TraceabilityEntry({
    required this.claim,
    required this.sourceTier,
    required this.evidence,
  });

  factory TraceabilityEntry.fromJson(Map<String, dynamic> json) {
    return TraceabilityEntry(
      claim: json['claim'] ?? '',
      sourceTier: json['source_tier'] ?? 'retrieved_knowledge_base',
      evidence: json['evidence'] ?? '',
    );
  }
}

class CellarBottle {
  final String id;
  final String? wineId;
  final String canonicalProducer;
  final String canonicalWineName;
  final String? cuvee;
  final int? vintage;
  final String? appellation;
  final String? wineType;
  final int bottleCount;
  final String? storageLocation;
  final String? userNotes;
  final String? drinkWindow;
  final String? createdAt;

  CellarBottle({
    required this.id,
    this.wineId,
    required this.canonicalProducer,
    required this.canonicalWineName,
    this.cuvee,
    this.vintage,
    this.appellation,
    this.wineType,
    this.bottleCount = 1,
    this.storageLocation,
    this.userNotes,
    this.drinkWindow,
    this.createdAt,
  });

  factory CellarBottle.fromJson(Map<String, dynamic> json) {
    return CellarBottle(
      id: json['id'] ?? '',
      wineId: json['wine_id'],
      canonicalProducer: json['canonical_producer'] ?? '',
      canonicalWineName: json['canonical_wine_name'] ?? '',
      cuvee: json['cuvee'],
      vintage: json['vintage'],
      appellation: json['appellation'],
      wineType: json['wine_type'],
      bottleCount: json['bottle_count'] ?? 1,
      storageLocation: json['storage_location'],
      userNotes: json['user_notes'],
      drinkWindow: json['drink_window'],
      createdAt: json['created_at'],
    );
  }

  Map<String, dynamic> toJson() => {
        'wine_id': wineId,
        'canonical_producer': canonicalProducer,
        'canonical_wine_name': canonicalWineName,
        'cuvee': cuvee,
        'vintage': vintage,
        'appellation': appellation,
        'wine_type': wineType,
        'bottle_count': bottleCount,
        'storage_location': storageLocation,
        'user_notes': userNotes,
        'drink_window': drinkWindow,
      };
}

class ScanHistoryItem {
  final String id;
  final String createdAt;
  final String? barcode;
  final String? canonicalProducer;
  final String? canonicalWineName;
  final int? vintage;
  final String? tier;
  final String? headline;

  ScanHistoryItem({
    required this.id,
    required this.createdAt,
    this.barcode,
    this.canonicalProducer,
    this.canonicalWineName,
    this.vintage,
    this.tier,
    this.headline,
  });

  factory ScanHistoryItem.fromJson(Map<String, dynamic> json) {
    return ScanHistoryItem(
      id: json['id'] ?? '',
      createdAt: json['created_at'] ?? '',
      barcode: json['barcode'],
      canonicalProducer: json['canonical_producer'],
      canonicalWineName: json['canonical_wine_name'],
      vintage: json['vintage'],
      tier: json['tier'],
      headline: json['headline'],
    );
  }
}

import '../config/app_constants.dart';
import '../models/transaction_item.dart';

/// Result of automatic categorization with confidence source.
class CategorizationResult {
  const CategorizationResult({
    required this.paymentType,
    required this.category,
  });

  final String paymentType;
  final String category;
}

/// High-efficiency, word-boundary-safe categorizer combining:
/// 1. Exact & token-level learning from the user's own transaction history
///    (works with custom categories and personal merchants).
/// 2. O(1) HashMap lookup over pre-indexed single-word keywords and phrases.
class SmartCategorizer {
  SmartCategorizer();

  static final RegExp _tokenRegex = RegExp(r'[a-z0-9]+');

  /// Single-word token -> CategorizationResult (O(1) lookup, no substring false positives).
  static final Map<String, CategorizationResult> _wordIndex = {
    // Food
    'food': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'swiggy': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'zomato': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'restaurant': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'cafe': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'coffee': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'tea': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'chai': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'snacks': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'tiffin': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'lunch': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'dinner': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'breakfast': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'bakery': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'pizza': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'burger': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'biryani': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'kfc': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'mcdonald': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'dominos': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'starbucks': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'haldiram': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'blinkit': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Food'),
    'zepto': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Food'),
    'instamart': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Food'),
    'dmart': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Food'),
    'bigbasket': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Food'),
    'grocery': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Food'),
    'groceries': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Food'),
    'supermarket': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Food'),
    'milk': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Food'),
    'vegetables': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Food'),
    'fruits': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Food'),
    'ration': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Food'),

    // Entertainment
    'entertainment': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'netflix': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'bookmyshow': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'movie': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'movies': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'cinema': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'pvr': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'inox': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'spotify': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'youtube': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'hotstar': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'jiohotstar': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'sonyliv': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'prime': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'gaming': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'steam': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'concert': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),

    // Transport
    'transport': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'uber': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'ola': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'rapido': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'cab': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'auto': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'rickshaw': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'petrol': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'diesel': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'fuel': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'metro': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'bus': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'train': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'irctc': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'flight': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'indigo': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'parking': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'toll': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'fastag': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),

    // Utilities
    'utilities': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'electricity': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'bescom': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'recharge': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Utilities'),
    'airtel': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Utilities'),
    'jio': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Utilities'),
    'vi': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Utilities'),
    'wifi': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'broadband': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'fiber': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'water': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'gas': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'cylinder': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'lpg': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'dth': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'postpaid': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Utilities'),
    'bill': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),

    // Healthcare
    'healthcare': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    'pharmacy': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    'apollo': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    'medplus': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    '1mg': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    'pharmeasy': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    'netmeds': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    'hospital': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    'clinic': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    'doctor': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    'medicine': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    'medicines': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    'dentist': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    'dental': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    'diagnostic': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
    'checkup': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),

    // Education
    'education': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Education'),
    'school': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Education'),
    'college': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Education'),
    'university': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Education'),
    'tuition': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Education'),
    'coaching': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Education'),
    'course': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Education'),
    'udemy': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Education'),
    'coursera': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Education'),
    'book': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Education'),
    'books': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Education'),
    'stationery': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Education'),
    'exam': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Education'),
    'fees': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Education'),
  };

  /// Multi-word phrases checked before single-token fallback.
  static final Map<String, CategorizationResult> _phraseIndex = {
    'prime video': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Entertainment'),
    'tata power': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'gas bill': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'water bill': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'power bill': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Utilities'),
    'school fees': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Education'),
    'tuition fees': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Education'),
    'metro card': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Transport'),
    'ice cream': const CategorizationResult(paymentType: AppConstants.paymentPersonal, category: 'Food'),
    'blood test': const CategorizationResult(paymentType: AppConstants.paymentFamily, category: 'Healthcare'),
  };

  /// Stopwords ignored during history token learning so common glue words don't bias predictions.
  static const Set<String> _stopwords = {
    'and',
    'for',
    'the',
    'with',
    'from',
    'to',
    'of',
    'in',
    'on',
    'at',
    'by',
    'upi',
    'pay',
    'paid',
    'payment',
    'bill',
    'online',
    'cash',
    'card',
  };

  final Map<String, CategorizationResult> _learnedExact = {};
  final Map<String, CategorizationResult> _learnedToken = {};

  /// Rebuilds the in-memory learned index from transaction history in O(N).
  void trainFromHistory(List<TransactionItem> transactions) {
    _learnedExact.clear();
    _learnedToken.clear();
    if (transactions.isEmpty) return;

    // Count (purpose -> category/paymentType) and (token -> category/paymentType)
    final exactCounts = <String, Map<String, int>>{};
    final tokenCounts = <String, Map<String, int>>{};

    for (final tx in transactions) {
      final cat = tx.category.trim();
      if (cat.isEmpty ||
          cat.toLowerCase() == AppConstants.fallbackDeletedCategory.toLowerCase()) {
        continue;
      }
      final key = '${tx.paymentType}|$cat';
      final normPurpose = _normalizePhrase(tx.purpose);
      if (normPurpose.isNotEmpty) {
        final bucket = exactCounts.putIfAbsent(normPurpose, () => <String, int>{});
        bucket[key] = (bucket[key] ?? 0) + 1;
      }

      for (final token in tokenize(tx.purpose)) {
        if (token.length < 3 || _stopwords.contains(token)) continue;
        final tBucket = tokenCounts.putIfAbsent(token, () => <String, int>{});
        tBucket[key] = (tBucket[key] ?? 0) + 1;
      }
    }

    exactCounts.forEach((purpose, counts) {
      _learnedExact[purpose] = _pickWinner(counts);
    });
    tokenCounts.forEach((token, counts) {
      _learnedToken[token] = _pickWinner(counts);
    });
  }

  static CategorizationResult _pickWinner(Map<String, int> counts) {
    late MapEntry<String, int> best;
    var initialized = false;
    for (final entry in counts.entries) {
      if (!initialized || entry.value > best.value) {
        best = entry;
        initialized = true;
      }
    }
    final parts = best.key.split('|');
    return CategorizationResult(
      paymentType: parts[0],
      category: parts.sublist(1).join('|'),
    );
  }

  static List<String> tokenize(String text) {
    final lower = text.toLowerCase();
    return _tokenRegex.allMatches(lower).map((m) => m.group(0)!).toList();
  }

  static String _normalizePhrase(String text) => tokenize(text).join(' ');

  /// Infers (category, paymentType) using:
  /// 1. Exact historical match for this purpose
  /// 2. Multi-word built-in phrase match
  /// 3. Learned token match from user history (including custom categories)
  /// 4. O(1) static token HashMap match
  /// Returns null if the purpose is too short or no confident match exists.
  CategorizationResult? infer(
    String purpose, {
    required Set<String> availableCategories,
  }) {
    final trimmed = purpose.trim();
    if (trimmed.length < 2 || availableCategories.isEmpty) return null;

    final tokens = tokenize(trimmed);
    if (tokens.isEmpty) return null;
    final normalized = tokens.join(' ');

    bool isAvailable(CategorizationResult? candidate) {
      if (candidate == null) return false;
      return availableCategories.any(
        (c) => c.toLowerCase() == candidate.category.toLowerCase(),
      );
    }

    String canonicalCategory(String raw) {
      for (final c in availableCategories) {
        if (c.toLowerCase() == raw.toLowerCase()) return c;
      }
      return raw;
    }

    CategorizationResult resolve(CategorizationResult match) => CategorizationResult(
          paymentType: match.paymentType,
          category: canonicalCategory(match.category),
        );

    // 1. Exact historical purpose match (highest signal, handles custom categories)
    final exactMatch = _learnedExact[normalized];
    if (isAvailable(exactMatch)) {
      return resolve(exactMatch!);
    }

    // 2. Multi-word static phrases
    if (tokens.length >= 2) {
      for (var i = 0; i < tokens.length - 1; i++) {
        final bigram = '${tokens[i]} ${tokens[i + 1]}';
        final phraseMatch = _phraseIndex[bigram];
        if (isAvailable(phraseMatch)) {
          return resolve(phraseMatch!);
        }
      }
    }

    // 3. Learned tokens from past user entries (supports custom categories/merchants)
    for (final token in tokens) {
      final learned = _learnedToken[token];
      if (isAvailable(learned)) {
        return resolve(learned!);
      }
    }

    // 4. O(1) built-in token lookup (word-boundary safe)
    for (final token in tokens) {
      final staticMatch = _wordIndex[token];
      if (isAvailable(staticMatch)) {
        return resolve(staticMatch!);
      }
    }

    return null;
  }
}

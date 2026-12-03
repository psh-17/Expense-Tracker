import 'package:intl/intl.dart';

/// Indian Rupee (INR) number, currency, and date formatting utilities.
class AppFormatters {
  AppFormatters._();

  /// Formats a numeric value using Indian grouping:
  /// 10580.00 -> "10,580.00", 100000.00 -> "1,00,000.00"
  static String formatInrNumber(double amount, {int decimals = 2}) {
    final isNegative = amount < 0;
    final absVal = amount.abs();
    final fixed = absVal.toStringAsFixed(decimals);
    final parts = fixed.split('.');
    final intPart = parts[0];
    final decPart = parts.length > 1 ? parts[1] : '';

    String groupedInt;
    if (intPart.length <= 3) {
      groupedInt = intPart;
    } else {
      final last3 = intPart.substring(intPart.length - 3);
      var rest = intPart.substring(0, intPart.length - 3);
      final groups = <String>[];
      while (rest.length > 2) {
        groups.insert(0, rest.substring(rest.length - 2));
        rest = rest.substring(0, rest.length - 2);
      }
      if (rest.isNotEmpty) {
        groups.insert(0, rest);
      }
      groups.add(last3);
      groupedInt = groups.join(',');
    }

    final result = decimals > 0 ? '$groupedInt.$decPart' : groupedInt;
    return isNegative ? '-$result' : result;
  }

  /// Formats amount as Indian Rupee string, e.g. '₹10,580.00' or '-₹500.00'
  static String formatCurrency(
    double amount, {
    String symbol = '₹',
    int decimals = 2,
  }) {
    final isNegative = amount < 0;
    final formattedNum = formatInrNumber(amount.abs(), decimals: decimals);
    return isNegative ? '-$symbol$formattedNum' : '$symbol$formattedNum';
  }

  /// Converts YYYY-MM-DD (or ISO timestamp) into 'DD MMM YYYY' (e.g., '11 Nov 2026').
  static String formatDisplayDate(String rawDate) {
    if (rawDate.trim().isEmpty) return '';
    try {
      final datePart = rawDate.split('T').first.split(' ').first;
      final dt = DateTime.parse(datePart);
      return DateFormat('dd MMM yyyy').format(dt);
    } catch (_) {
      return rawDate;
    }
  }

  /// Returns YYYY-MM-DD for a DateTime.
  static String toIsoDate(DateTime dt) => DateFormat('yyyy-MM-dd').format(dt);

  /// Returns today's date formatted as YYYY-MM-DD.
  static String todayIsoDate() => toIsoDate(DateTime.now());
}

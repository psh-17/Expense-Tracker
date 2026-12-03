import '../config/app_constants.dart';

/// Application settings row stored in the SQLite `settings` table (id = 1).
class AppSettings {
  const AppSettings({
    this.id = 1,
    this.initialBalance = AppConstants.defaultInitialBalance,
    this.cashInitialBalance = AppConstants.defaultCashInitialBalance,
    this.currency = AppConstants.defaultCurrency,
    this.currencyCode = AppConstants.defaultCurrencyCode,
    this.theme = 'light',
    this.createdAt,
    this.updatedAt,
  });

  final int id;
  final double initialBalance;
  final double cashInitialBalance;
  final String currency;
  final String currencyCode;
  final String theme;
  final String? createdAt;
  final String? updatedAt;

  bool get isDarkTheme => theme.toLowerCase() == 'dark';

  AppSettings copyWith({
    int? id,
    double? initialBalance,
    double? cashInitialBalance,
    String? currency,
    String? currencyCode,
    String? theme,
    String? createdAt,
    String? updatedAt,
  }) {
    return AppSettings(
      id: id ?? this.id,
      initialBalance: initialBalance ?? this.initialBalance,
      cashInitialBalance: cashInitialBalance ?? this.cashInitialBalance,
      currency: currency ?? this.currency,
      currencyCode: currencyCode ?? this.currencyCode,
      theme: theme ?? this.theme,
      createdAt: createdAt ?? this.createdAt,
      updatedAt: updatedAt ?? this.updatedAt,
    );
  }

  factory AppSettings.fromMap(Map<String, Object?> map) {
    return AppSettings(
      id: (map['id'] as num?)?.toInt() ?? 1,
      initialBalance: (map['initial_balance'] as num?)?.toDouble() ?? 0.0,
      cashInitialBalance: (map['cash_initial_balance'] as num?)?.toDouble() ?? 0.0,
      currency: (map['currency'] as String?) ?? AppConstants.defaultCurrency,
      currencyCode: (map['currency_code'] as String?) ?? AppConstants.defaultCurrencyCode,
      theme: (map['theme'] as String?) ?? 'light',
      createdAt: map['created_at'] as String?,
      updatedAt: map['updated_at'] as String?,
    );
  }

  Map<String, Object?> toJson() => {
        'id': id,
        'initial_balance': initialBalance,
        'cash_initial_balance': cashInitialBalance,
        'currency': currency,
        'currency_code': currencyCode,
        'theme': theme,
        'created_at': createdAt,
        'updated_at': updatedAt,
      };
}

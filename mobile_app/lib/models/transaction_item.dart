import '../config/app_constants.dart';

/// Represents a financial transaction matching the desktop SQLite schema.
class TransactionItem {
  const TransactionItem({
    this.transactionId,
    required this.transactionDate,
    required this.amount,
    required this.transactionType,
    required this.purpose,
    this.paymentType = AppConstants.paymentPersonal,
    this.category = AppConstants.defaultCategory,
    this.source = AppConstants.sourceAccount,
    this.valueDate,
    this.referenceNumber,
    this.createdAt,
    this.updatedAt,
    this.sNo,
    this.previousBalance,
    this.netBalance,
  });

  final int? transactionId;
  final String transactionDate; // YYYY-MM-DD
  final double amount;
  final String transactionType; // 'Credit' or 'Debit'
  final String purpose;
  final String paymentType; // 'Personal', 'Family', "Grandparent's Family"
  final String category;
  final String source; // 'Account' or 'Cash'
  final String? valueDate;
  final String? referenceNumber;
  final String? createdAt;
  final String? updatedAt;

  // Dynamically computed running-ledger fields (not persisted in DB)
  final int? sNo;
  final double? previousBalance;
  final double? netBalance;

  bool get isCredit => transactionType.toLowerCase() == 'credit';
  bool get isDebit => transactionType.toLowerCase() == 'debit';
  bool get isCash => source.toLowerCase() == 'cash';
  bool get isAccount => !isCash;
  bool get isPersonal => paymentType.toLowerCase() == 'personal';
  bool get isFamily => paymentType.toLowerCase() == 'family';
  bool get isGrandparentsFamily => paymentType.toLowerCase() == "grandparent's family";

  void validate() {
    if (transactionDate.trim().isEmpty) {
      throw ArgumentError('Transaction date is required.');
    }
    final datePattern = RegExp(r'^\d{4}-\d{2}-\d{2}$');
    if (!datePattern.hasMatch(transactionDate.trim()) ||
        DateTime.tryParse(transactionDate.trim()) == null) {
      throw ArgumentError('Invalid date format. Expected YYYY-MM-DD.');
    }
    if (amount.isNaN || amount <= 0) {
      throw ArgumentError('Amount must be greater than zero.');
    }
    if (!AppConstants.transactionTypes.contains(transactionType)) {
      throw ArgumentError('Transaction type must be Credit or Debit.');
    }
    if (purpose.trim().isEmpty) {
      throw ArgumentError('Purpose / description is required.');
    }
    if (!AppConstants.paymentTypes.contains(paymentType)) {
      throw ArgumentError('Invalid payment type: $paymentType');
    }
    if (!AppConstants.paymentSources.contains(source)) {
      throw ArgumentError('Invalid payment source: $source');
    }
    if (category.trim().isEmpty) {
      throw ArgumentError('Category cannot be empty.');
    }
  }

  TransactionItem copyWith({
    int? transactionId,
    String? transactionDate,
    double? amount,
    String? transactionType,
    String? purpose,
    String? paymentType,
    String? category,
    String? source,
    String? valueDate,
    String? referenceNumber,
    String? createdAt,
    String? updatedAt,
    int? sNo,
    double? previousBalance,
    double? netBalance,
  }) {
    return TransactionItem(
      transactionId: transactionId ?? this.transactionId,
      transactionDate: transactionDate ?? this.transactionDate,
      amount: amount ?? this.amount,
      transactionType: transactionType ?? this.transactionType,
      purpose: purpose ?? this.purpose,
      paymentType: paymentType ?? this.paymentType,
      category: category ?? this.category,
      source: source ?? this.source,
      valueDate: valueDate ?? this.valueDate,
      referenceNumber: referenceNumber ?? this.referenceNumber,
      createdAt: createdAt ?? this.createdAt,
      updatedAt: updatedAt ?? this.updatedAt,
      sNo: sNo ?? this.sNo,
      previousBalance: previousBalance ?? this.previousBalance,
      netBalance: netBalance ?? this.netBalance,
    );
  }

  factory TransactionItem.fromMap(Map<String, Object?> map) {
    return TransactionItem(
      transactionId: (map['transaction_id'] as num?)?.toInt(),
      transactionDate: (map['transaction_date'] as String?) ?? '',
      amount: (map['amount'] as num?)?.toDouble() ?? 0.0,
      transactionType: (map['transaction_type'] as String?) ?? AppConstants.typeDebit,
      purpose: (map['purpose'] as String?) ?? '',
      paymentType: (map['payment_type'] as String?) ?? AppConstants.paymentPersonal,
      category: (map['category'] as String?) ?? AppConstants.defaultCategory,
      source: (map['source'] as String?) ?? AppConstants.sourceAccount,
      valueDate: map['value_date'] as String?,
      referenceNumber: map['reference_number'] as String?,
      createdAt: map['created_at'] as String?,
      updatedAt: map['updated_at'] as String?,
    );
  }

  Map<String, Object?> toJson() => {
        'transaction_id': transactionId,
        'transaction_date': transactionDate,
        'amount': amount,
        'transaction_type': transactionType,
        'purpose': purpose,
        'payment_type': paymentType,
        'category': category,
        'source': source,
        'value_date': valueDate,
        'reference_number': referenceNumber,
        'created_at': createdAt,
        'updated_at': updatedAt,
      };
}

/// Application-wide constants matching the Windows desktop Expense Tracker.
class AppConstants {
  AppConstants._();

  static const String appName = 'Personal & Family Expense Tracker';
  static const String appVersion = '1.0.0';
  static const String dbFileName = 'expense_tracker.db';

  static const double defaultInitialBalance = 10580.0;
  static const double defaultCashInitialBalance = 0.0;
  static const String defaultCurrency = '₹';
  static const String defaultCurrencyCode = 'INR';

  static const String sourceAccount = 'Account';
  static const String sourceCash = 'Cash';
  static const List<String> paymentSources = [sourceAccount, sourceCash];

  static const String typeCredit = 'Credit';
  static const String typeDebit = 'Debit';
  static const List<String> transactionTypes = [typeCredit, typeDebit];

  static const String paymentPersonal = 'Personal';
  static const String paymentFamily = 'Family';
  static const String paymentGrandparents = "Grandparent's Family";
  static const List<String> paymentTypes = [
    paymentPersonal,
    paymentFamily,
    paymentGrandparents,
  ];

  static const String defaultCategory = 'Food';
  static const String fallbackDeletedCategory = 'Uncategorized';
  static const List<String> defaultCategories = [
    'Food',
    'Entertainment',
    'Transport',
    'Utilities',
    'Healthcare',
    'Education',
  ];
}

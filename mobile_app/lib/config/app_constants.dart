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

  static const String defaultCategory = 'Other';
  static const List<String> defaultCategories = [
    'Food',
    'Groceries',
    'Banking',
    'Entertainment',
    'Shopping',
    'Utilities',
    'Transport',
    'Healthcare',
    'Housing & Rent',
    'Education',
    'Subscriptions',
    'Salary & Income',
    'Transfers',
    'Other',
  ];

  /// Lightweight keyword rules matching desktop utils/categorizer.py
  static const Map<String, ({String paymentType, String category})> keywordRules = {
    'swiggy': (paymentType: paymentPersonal, category: 'Food'),
    'zomato': (paymentType: paymentPersonal, category: 'Food'),
    'restaurant': (paymentType: paymentPersonal, category: 'Food'),
    'cafe': (paymentType: paymentPersonal, category: 'Food'),
    'coffee': (paymentType: paymentPersonal, category: 'Food'),
    'snacks': (paymentType: paymentPersonal, category: 'Food'),
    'food': (paymentType: paymentPersonal, category: 'Food'),
    'blinkit': (paymentType: paymentFamily, category: 'Groceries'),
    'zepto': (paymentType: paymentFamily, category: 'Groceries'),
    'instamart': (paymentType: paymentFamily, category: 'Groceries'),
    'dmart': (paymentType: paymentFamily, category: 'Groceries'),
    'bigbasket': (paymentType: paymentFamily, category: 'Groceries'),
    'grocery': (paymentType: paymentFamily, category: 'Groceries'),
    'groceries': (paymentType: paymentFamily, category: 'Groceries'),
    'milk': (paymentType: paymentFamily, category: 'Groceries'),
    'netflix': (paymentType: paymentPersonal, category: 'Entertainment'),
    'bookmyshow': (paymentType: paymentPersonal, category: 'Entertainment'),
    'movie': (paymentType: paymentPersonal, category: 'Entertainment'),
    'spotify': (paymentType: paymentPersonal, category: 'Subscriptions'),
    'youtube': (paymentType: paymentPersonal, category: 'Subscriptions'),
    'amazon': (paymentType: paymentPersonal, category: 'Shopping'),
    'flipkart': (paymentType: paymentPersonal, category: 'Shopping'),
    'electricity': (paymentType: paymentFamily, category: 'Utilities'),
    'recharge': (paymentType: paymentPersonal, category: 'Utilities'),
    'airtel': (paymentType: paymentPersonal, category: 'Utilities'),
    'jio': (paymentType: paymentPersonal, category: 'Utilities'),
    'uber': (paymentType: paymentPersonal, category: 'Transport'),
    'ola': (paymentType: paymentPersonal, category: 'Transport'),
    'petrol': (paymentType: paymentPersonal, category: 'Transport'),
    'metro': (paymentType: paymentPersonal, category: 'Transport'),
    'pharmacy': (paymentType: paymentFamily, category: 'Healthcare'),
    'apollo': (paymentType: paymentFamily, category: 'Healthcare'),
    'hospital': (paymentType: paymentFamily, category: 'Healthcare'),
    'medicine': (paymentType: paymentFamily, category: 'Healthcare'),
    'rent': (paymentType: paymentFamily, category: 'Housing & Rent'),
    'salary': (paymentType: paymentPersonal, category: 'Salary & Income'),
    'bonus': (paymentType: paymentPersonal, category: 'Salary & Income'),
    'atm': (paymentType: paymentPersonal, category: 'Banking'),
    'interest': (paymentType: paymentPersonal, category: 'Banking'),
  };

  static ({String paymentType, String category})? inferFromPurpose(String purpose) {
    final lower = purpose.toLowerCase();
    for (final entry in keywordRules.entries) {
      if (lower.contains(entry.key)) {
        return entry.value;
      }
    }
    return null;
  }
}

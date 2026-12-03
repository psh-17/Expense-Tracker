import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:personal_expense_tracker/config/app_constants.dart';
import 'package:personal_expense_tracker/data/database_helper.dart';
import 'package:personal_expense_tracker/main.dart';
import 'package:personal_expense_tracker/models/app_settings.dart';
import 'package:personal_expense_tracker/models/transaction_item.dart';
import 'package:personal_expense_tracker/services/ledger_service.dart';
import 'package:personal_expense_tracker/services/sync_export_service.dart';

class _FakeDatabaseHelper extends DatabaseHelper {
  AppSettings _settings = const AppSettings();
  final List<String> _categories = List<String>.from(AppConstants.defaultCategories);
  final List<TransactionItem> _txs = [];
  int _nextId = 1;

  @override
  Future<AppSettings> getSettings() async => _settings;

  @override
  Future<List<String>> getCategories() async => List<String>.from(_categories);

  @override
  Future<List<({String name, bool isDefault, int txCount})>> getCategoryRecords() async {
    return _categories
        .map(
          (c) => (
            name: c,
            isDefault: AppConstants.defaultCategories.contains(c),
            txCount: _txs.where((t) => t.category.toLowerCase() == c.toLowerCase()).length,
          ),
        )
        .toList();
  }

  @override
  Future<List<TransactionItem>> getAllRawTransactions({
    bool ascending = true,
    String? source,
  }) async {
    final items = _txs.where((t) {
      if (source != null && AppConstants.paymentSources.contains(source)) {
        return t.source == source;
      }
      return true;
    }).toList();
    items.sort((a, b) {
      final d = a.transactionDate.compareTo(b.transactionDate);
      if (d != 0) return d;
      return (a.transactionId ?? 0).compareTo(b.transactionId ?? 0);
    });
    return ascending ? items : items.reversed.toList();
  }

  @override
  Future<int> insertTransaction(TransactionItem tx) async {
    tx.validate();
    final id = _nextId++;
    _txs.add(tx.copyWith(transactionId: id, createdAt: DateTime.now().toIso8601String()));
    return id;
  }

  @override
  Future<bool> updateTransaction(TransactionItem tx) async {
    tx.validate();
    final idx = _txs.indexWhere((t) => t.transactionId == tx.transactionId);
    if (idx < 0) return false;
    _txs[idx] = tx;
    return true;
  }

  @override
  Future<bool> deleteTransaction(int transactionId) async {
    final before = _txs.length;
    _txs.removeWhere((t) => t.transactionId == transactionId);
    return _txs.length < before;
  }

  @override
  Future<void> updateInitialBalance(double newBalance) async {
    _settings = _settings.copyWith(initialBalance: newBalance);
  }

  @override
  Future<void> updateCashInitialBalance(double newBalance) async {
    _settings = _settings.copyWith(cashInitialBalance: newBalance);
  }

  @override
  Future<void> updateTheme(String theme) async {
    _settings = _settings.copyWith(theme: theme);
  }

  @override
  Future<String> addCategory(String name) async {
    final clean = name.trim();
    if (!_categories.contains(clean)) {
      _categories.add(clean);
    }
    return clean;
  }

  @override
  Future<bool> deleteCategory(String name) async {
    return _categories.remove(name);
  }
}

void main() {
  testWidgets('Simplified mobile app renders Home, adds expense, navigates tabs, and toggles theme',
      (tester) async {
    final dbHelper = _FakeDatabaseHelper();
    final ledger = LedgerService(dbHelper);
    await ledger.initialize();
    final syncService = SyncExportService(ledger);

    await tester.pumpWidget(
      ExpenseTrackerMobileApp(
        ledgerService: ledger,
        syncService: syncService,
      ),
    );
    await tester.pumpAndSettle();

    // Home displays starting Total Balance (₹10,580.00) and 1-tap buttons
    expect(find.text('TOTAL BALANCE'), findsOneWidget);
    expect(find.text('₹10,580.00'), findsAtLeastNWidgets(1));
    expect(find.text('Add Expense'), findsOneWidget);
    expect(find.text('Add Income'), findsOneWidget);

    // Tap Add Expense and save a ₹580 expense with just Amount + Purpose
    await tester.tap(find.text('Add Expense'));
    await tester.pumpAndSettle();
    expect(find.text('New Expense'), findsOneWidget);

    await tester.enterText(find.widgetWithText(TextFormField, 'Amount'), '580');
    await tester.enterText(
      find.widgetWithText(TextFormField, 'What is this for?'),
      'Coffee & Snacks',
    );
    await tester.ensureVisible(find.text('Save'));
    await tester.tap(find.text('Save'));
    await tester.pumpAndSettle();

    expect(ledger.accountBalance, 10000.0);
    await tester.scrollUntilVisible(
      find.text('Coffee & Snacks'),
      200,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.text('Coffee & Snacks'), findsAtLeastNWidgets(1));

    // Tap existing transaction to modify it (Edit Entry flow)
    await tester.tap(find.text('Coffee & Snacks').first);
    await tester.pumpAndSettle();
    expect(find.text('Edit Entry'), findsOneWidget);

    await tester.enterText(find.widgetWithText(TextFormField, 'Amount'), '750');
    await tester.enterText(
      find.widgetWithText(TextFormField, 'What is this for?'),
      'Coffee & Lunch',
    );
    await tester.ensureVisible(find.text('Save Changes'));
    await tester.tap(find.text('Save Changes'));
    await tester.pumpAndSettle();

    expect(ledger.accountBalance, 9830.0);
    expect(find.text('Coffee & Lunch'), findsAtLeastNWidgets(1));

    // Switch to History, verify Monthly and Filter by Date chips work
    await tester.tap(find.descendant(of: find.byType(NavigationBar), matching: find.text('History')));
    await tester.pumpAndSettle();
    expect(find.text('Coffee & Lunch'), findsAtLeastNWidgets(1));

    await tester.tap(find.text('Monthly'));
    await tester.pumpAndSettle();
    expect(find.text('Coffee & Lunch'), findsAtLeastNWidgets(1));

    await tester.tap(find.text('Filter by Date'));
    await tester.pumpAndSettle();
    expect(find.text('Pick a Single Date'), findsOneWidget);
    await tester.tap(find.text('Today'));
    await tester.pumpAndSettle();
    expect(find.text('Coffee & Lunch'), findsAtLeastNWidgets(1));

    // Switch to Cash, Analytics, and More tabs
    await tester.tap(find.descendant(of: find.byType(NavigationBar), matching: find.text('Cash')));
    await tester.pumpAndSettle();
    expect(find.text('CASH IN HAND'), findsOneWidget);

    await tester.tap(find.descendant(of: find.byType(NavigationBar), matching: find.text('Analytics')));
    await tester.pumpAndSettle();
    expect(find.text('Income vs Spending'), findsOneWidget);
    expect(find.text('Spending by Category'), findsOneWidget);
    await tester.tap(find.text('Monthly'));
    await tester.pumpAndSettle();
    expect(find.text('Select Month'), findsOneWidget);
    await tester.tap(find.text('All Time'));
    await tester.pumpAndSettle();

    await tester.tap(find.descendant(of: find.byType(NavigationBar), matching: find.text('More')));
    await tester.pumpAndSettle();
    expect(find.text('Save Backup'), findsOneWidget);

    await tester.ensureVisible(find.text('Dark Mode'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Dark Mode'));
    await tester.pumpAndSettle();
    expect(ledger.settings.isDarkTheme, isTrue);

    // Open Categories manager in More tab and delete a built-in category ('Education')
    await tester.ensureVisible(find.text('Categories'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Categories'));
    await tester.pumpAndSettle();
    expect(find.text('Food'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.text('Education'),
      100,
      scrollable: find.byType(Scrollable).last,
    );
    expect(find.text('Education'), findsOneWidget);
    await tester.tap(find.byTooltip('Delete Education'));
    await tester.pumpAndSettle();
    expect(ledger.categories.contains('Education'), isFalse);
    await tester.tap(find.text('Done'));
    await tester.pumpAndSettle();

    // Edit Starting Bank Balance via More tab dialog
    await tester.ensureVisible(find.text('Starting Bank Balance'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Starting Bank Balance'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField).last, '12000');
    await tester.tap(find.text('Save'));
    await tester.pumpAndSettle();
    expect(ledger.settings.initialBalance, 12000.0);
    expect(ledger.accountBalance, 11250.0);

    // Return to History and delete the entry cleanly
    await tester.tap(find.descendant(of: find.byType(NavigationBar), matching: find.text('History')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Coffee & Lunch').first);
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Delete entry'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Delete'));
    await tester.pumpAndSettle();
    expect(ledger.getLedger(source: 'All'), isEmpty);
    expect(ledger.accountBalance, 12000.0);
  });
}

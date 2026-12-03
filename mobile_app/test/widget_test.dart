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
  testWidgets('Mobile app renders core tabs, adds transaction, and toggles theme', (tester) async {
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

    // Dashboard displays starting Account balance (₹10,580.00)
    expect(find.text('ACCOUNT NET BALANCE'), findsOneWidget);
    expect(find.text('₹10,580.00'), findsAtLeastNWidgets(1));

    // Open Add Entry form and create a ₹580 Debit transaction
    await tester.tap(find.text('Add Entry'));
    await tester.pumpAndSettle();
    expect(find.text('Add Transaction'), findsOneWidget);

    await tester.enterText(find.widgetWithText(TextFormField, 'Amount'), '580');
    await tester.enterText(
      find.widgetWithText(TextFormField, 'Purpose / Description'),
      'Coffee & Snacks',
    );
    await tester.ensureVisible(find.text('Save Transaction'));
    await tester.tap(find.text('Save Transaction'));
    await tester.pumpAndSettle();

    expect(ledger.accountBalance, 10000.0);
    await tester.scrollUntilVisible(
      find.text('Coffee & Snacks'),
      200,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.text('Coffee & Snacks'), findsAtLeastNWidgets(1));

    // Switch to Ledger, Cash, and Sync tabs
    await tester.tap(find.descendant(of: find.byType(NavigationBar), matching: find.text('Ledger')));
    await tester.pumpAndSettle();
    expect(find.text('Transactions Ledger'), findsOneWidget);
    expect(find.text('Coffee & Snacks'), findsAtLeastNWidgets(1));

    await tester.tap(find.descendant(of: find.byType(NavigationBar), matching: find.text('Cash')));
    await tester.pumpAndSettle();
    expect(find.text('CASH IN HAND'), findsOneWidget);

    await tester.tap(find.descendant(of: find.byType(NavigationBar), matching: find.text('Sync')));
    await tester.pumpAndSettle();
    expect(find.text('Export SQLite Database (.db)'), findsOneWidget);

    await tester.scrollUntilVisible(
      find.text('Dark Mode'),
      200,
      scrollable: find.byType(Scrollable).last,
    );
    await tester.ensureVisible(find.text('Dark Mode'));
    await tester.pumpAndSettle();
    expect(find.text('Dark Mode'), findsOneWidget);
    await tester.tap(find.text('Dark Mode'));
    await tester.pumpAndSettle();
    expect(ledger.settings.isDarkTheme, isTrue);
  });
}

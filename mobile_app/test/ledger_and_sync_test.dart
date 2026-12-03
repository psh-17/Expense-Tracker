import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:path/path.dart' as p;
import 'package:personal_expense_tracker/config/app_constants.dart';
import 'package:personal_expense_tracker/data/database_helper.dart';
import 'package:personal_expense_tracker/models/transaction_item.dart';
import 'package:personal_expense_tracker/services/ledger_service.dart';
import 'package:personal_expense_tracker/services/sync_export_service.dart';
import 'package:personal_expense_tracker/utils/formatters.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

void main() {
  sqfliteFfiInit();

  late Directory tempDir;
  late DatabaseHelper dbHelper;
  late LedgerService ledger;
  late SyncExportService syncService;

  setUp(() async {
    tempDir = await Directory.systemTemp.createTemp('expense_mobile_test_');
    dbHelper = DatabaseHelper(
      dbFactory: databaseFactoryFfi,
      overrideDbPath: p.join(tempDir.path, 'expense_tracker.db'),
    );
    ledger = LedgerService(dbHelper);
    await ledger.initialize();
    syncService = SyncExportService(ledger);
  });

  tearDown(() async {
    await dbHelper.close();
    if (await tempDir.exists()) {
      await tempDir.delete(recursive: true);
    }
  });

  test('Indian Rupee formatting matches desktop convention', () {
    expect(AppFormatters.formatCurrency(10580.0), '₹10,580.00');
    expect(AppFormatters.formatCurrency(100000.0), '₹1,00,000.00');
    expect(AppFormatters.formatCurrency(-500.5), '-₹500.50');
    expect(AppFormatters.formatDisplayDate('2026-11-11'), '11 Nov 2026');
  });

  test('Dynamic running balances compute separately for Account and Cash', () async {
    await ledger.updateInitialBalance(10000.0);
    await ledger.updateCashInitialBalance(1500.0);

    await ledger.addTransaction(
      const TransactionItem(
        transactionDate: '2026-11-01',
        amount: 2000.0,
        transactionType: AppConstants.typeCredit,
        purpose: 'Freelance Payout',
        paymentType: AppConstants.paymentPersonal,
        category: 'Salary & Income',
        source: AppConstants.sourceAccount,
      ),
    );
    await ledger.addTransaction(
      const TransactionItem(
        transactionDate: '2026-11-02',
        amount: 750.0,
        transactionType: AppConstants.typeDebit,
        purpose: 'Blinkit Groceries',
        paymentType: AppConstants.paymentFamily,
        category: 'Groceries',
        source: AppConstants.sourceAccount,
      ),
    );
    await ledger.addTransaction(
      const TransactionItem(
        transactionDate: '2026-11-02',
        amount: 300.0,
        transactionType: AppConstants.typeDebit,
        purpose: 'Cash Snacks',
        paymentType: AppConstants.paymentPersonal,
        category: 'Food',
        source: AppConstants.sourceCash,
      ),
    );

    final acct = ledger.getLedger(source: AppConstants.sourceAccount);
    expect(acct.length, 2);
    expect(acct[0].previousBalance, 10000.0);
    expect(acct[0].netBalance, 12000.0);
    expect(acct[1].previousBalance, 12000.0);
    expect(acct[1].netBalance, 11250.0);
    expect(ledger.accountBalance, 11250.0);

    final cash = ledger.getLedger(source: AppConstants.sourceCash);
    expect(cash.length, 1);
    expect(cash[0].previousBalance, 1500.0);
    expect(cash[0].netBalance, 1200.0);
    expect(ledger.cashBalance, 1200.0);
    expect(ledger.combinedBalance, 12450.0);
  });

  test('JSON and CSV sync exports and imports skip duplicates cleanly', () async {
    await ledger.updateInitialBalance(5000.0);
    await ledger.addTransaction(
      const TransactionItem(
        transactionDate: '2026-11-05',
        amount: 450.0,
        transactionType: AppConstants.typeDebit,
        purpose: 'Swiggy Dinner',
        paymentType: AppConstants.paymentPersonal,
        category: 'Food',
        source: AppConstants.sourceAccount,
      ),
    );

    final jsonPayload = await syncService.buildJsonExportPayload();
    final csvPayload = syncService.buildCsvContent(source: 'All');
    expect(csvPayload.contains('Swiggy Dinner'), isTrue);

    // Importing the same JSON in merge mode should skip 1 duplicate
    final mergeDup = await syncService.importFromJsonString(jsonPayload);
    expect(mergeDup.importedCount, 0);
    expect(mergeDup.skippedCount, 1);

    // Importing a desktop-style CSV with one existing + one new entry
    const desktopCsv = '''
# Personal & Family Expense Tracker Ledger
# Initial Balance: 5000.00

S.No,Date,Amount (₹),Credit/Debit,Purpose,Type of Payment,Category,Previous Balance (₹),Net Balance (₹),Value Date,Reference No
1,2026-11-05,450.00,Debit,Swiggy Dinner,Personal,Food,5000.00,4550.00,,
2,2026-11-06,1200.00,Debit,Apollo Pharmacy,Grandparent's Family,Healthcare,4550.00,3350.00,,REF123
''';
    final csvRes = await syncService.importFromCsvString(desktopCsv);
    expect(csvRes.importedCount, 1);
    expect(csvRes.skippedCount, 1);
    expect(ledger.accountBalance, 3350.0);
  });

  test('SQLite database backup export and restore round-trips cleanly', () async {
    await ledger.updateInitialBalance(8000.0);
    await ledger.addTransaction(
      const TransactionItem(
        transactionDate: '2026-11-10',
        amount: 500.0,
        transactionType: AppConstants.typeDebit,
        purpose: 'Metro Card',
        paymentType: AppConstants.paymentPersonal,
        category: 'Transport',
      ),
    );

    final backupPath = p.join(tempDir.path, 'desktop_backup.db');
    await dbHelper.exportDatabaseToFile(backupPath);
    expect(await File(backupPath).exists(), isTrue);

    // Mutate current DB, then restore from backup
    await dbHelper.clearAllTransactions();
    await ledger.refresh();
    expect(ledger.getLedger(source: 'All'), isEmpty);

    await syncService.restoreDatabaseFromFile(backupPath);
    expect(ledger.getLedger(source: 'All').length, 1);
    expect(ledger.accountBalance, 7500.0);
  });

  test('Analytics calculates monthly trends, category shares, and wallet totals', () async {
    await ledger.addTransaction(
      const TransactionItem(
        transactionDate: '2026-10-05',
        amount: 3000.0,
        transactionType: AppConstants.typeCredit,
        purpose: 'Salary',
        paymentType: AppConstants.paymentPersonal,
        category: 'Salary & Income',
        source: AppConstants.sourceAccount,
      ),
    );
    await ledger.addTransaction(
      const TransactionItem(
        transactionDate: '2026-10-12',
        amount: 600.0,
        transactionType: AppConstants.typeDebit,
        purpose: 'Groceries',
        paymentType: AppConstants.paymentFamily,
        category: 'Groceries',
        source: AppConstants.sourceAccount,
      ),
    );
    await ledger.addTransaction(
      const TransactionItem(
        transactionDate: '2026-11-02',
        amount: 400.0,
        transactionType: AppConstants.typeDebit,
        purpose: 'Cash Coffee',
        paymentType: AppConstants.paymentPersonal,
        category: 'Food',
        source: AppConstants.sourceCash,
      ),
    );

    final all = ledger.getAnalytics();
    expect(all.totalIncome, 3000.0);
    expect(all.totalSpent, 1000.0);
    expect(all.netSaved, 2000.0);
    expect(all.categories.first.name, 'Groceries');
    expect(all.categories.first.percentage, 60.0);
    expect(all.monthlySeries.length, 2);
    expect(all.bankSpent, 600.0);
    expect(all.cashSpent, 400.0);

    final novOnly = ledger.getAnalytics(periodMode: 'monthly', periodValue: '2026-11');
    expect(novOnly.totalSpent, 400.0);
    expect(novOnly.totalIncome, 0.0);

    final octHistory = ledger.filterTransactions(monthKey: '2026-10');
    expect(octHistory.length, 2);

    final singleDayHistory = ledger.filterTransactions(
      fromDate: '2026-10-12',
      toDate: '2026-10-12',
    );
    expect(singleDayHistory.length, 1);
    expect(singleDayHistory.first.purpose, 'Groceries');
  });

  test('Only the 6 built-in categories are seeded and every category can be deleted', () async {
    expect(
      ledger.categories,
      equals([
        'Food',
        'Entertainment',
        'Transport',
        'Utilities',
        'Healthcare',
        'Education',
      ]),
    );

    await ledger.addTransaction(
      const TransactionItem(
        transactionDate: '2026-11-15',
        amount: 250.0,
        transactionType: AppConstants.typeDebit,
        purpose: 'Lunch',
        paymentType: AppConstants.paymentPersonal,
        category: 'Food',
      ),
    );

    // Delete built-in category 'Food' -> succeeds and reassigns transaction to Uncategorized
    final deletedFood = await ledger.deleteCategory('Food');
    expect(deletedFood, isTrue);
    expect(ledger.categories.contains('Food'), isFalse);
    expect(ledger.getLedger().first.category, AppConstants.fallbackDeletedCategory);

    // Reopen database -> deleted built-in category stays deleted (not re-seeded)
    await dbHelper.close();
    final reopenedHelper = DatabaseHelper(
      dbFactory: databaseFactoryFfi,
      overrideDbPath: p.join(tempDir.path, 'expense_tracker.db'),
    );
    final reopenedLedger = LedgerService(reopenedHelper);
    await reopenedLedger.initialize();
    expect(reopenedLedger.categories.contains('Food'), isFalse);

    // Delete every remaining category cleanly
    for (final cat in List<String>.from(reopenedLedger.categories)) {
      expect(await reopenedLedger.deleteCategory(cat), isTrue);
    }
    expect(reopenedLedger.categories, isEmpty);
    await reopenedHelper.close();
  });

  test('SmartCategorizer avoids false substring matches, learns custom categories, and respects deletions',
      () async {
    // 1. Word-boundary accuracy: 'Business' must not match 'bus', 'Dinner' matches 'Food'
    final bizDinner = ledger.suggestCategorization('Business Dinner');
    expect(bizDinner?.category, 'Food');

    // 'Cable' must not match 'cab', 'Facebook' must not match 'book'
    expect(ledger.suggestCategorization('Cable Service'), isNull);
    expect(ledger.suggestCategorization('Facebook Ads'), isNull);

    // 2. Learns from past user transactions including custom categories
    await ledger.addCategory('Fitness');
    await ledger.addTransaction(
      const TransactionItem(
        transactionDate: '2026-11-20',
        amount: 1500.0,
        transactionType: AppConstants.typeDebit,
        purpose: 'Cultfit Gym',
        paymentType: AppConstants.paymentPersonal,
        category: 'Fitness',
      ),
    );
    final learnedExact = ledger.suggestCategorization('Cultfit Gym');
    expect(learnedExact?.category, 'Fitness');
    final learnedToken = ledger.suggestCategorization('Monthly Gym Renewal');
    expect(learnedToken?.category, 'Fitness');

    // 3. Respects deleted categories (never suggests a deleted category)
    await ledger.deleteCategory('Transport');
    expect(ledger.suggestCategorization('Uber Ride'), isNull);
  });
}

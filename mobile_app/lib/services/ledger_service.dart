import 'dart:collection';

import 'package:flutter/foundation.dart';

import '../config/app_constants.dart';
import '../data/database_helper.dart';
import '../models/app_settings.dart';
import '../models/transaction_item.dart';

/// Aggregated summary figures matching the desktop dashboard metrics.
class DashboardSummary {
  const DashboardSummary({
    required this.initialBalance,
    required this.totalCredits,
    required this.totalDebits,
    required this.currentNetBalance,
    required this.totalPersonalExpenses,
    required this.totalFamilyExpenses,
    required this.totalGrandparentsExpenses,
    required this.categoryExpenses,
    required this.topCategoryName,
    required this.topCategoryAmount,
    required this.totalTransactions,
    required this.currency,
  });

  final double initialBalance;
  final double totalCredits;
  final double totalDebits;
  final double currentNetBalance;
  final double totalPersonalExpenses;
  final double totalFamilyExpenses;
  final double totalGrandparentsExpenses;
  final Map<String, double> categoryExpenses;
  final String topCategoryName;
  final double topCategoryAmount;
  final int totalTransactions;
  final String currency;
}

/// Core business logic: dynamic running-balance calculation for Account and Cash ledgers,
/// filtering, summary aggregation, and ChangeNotifier state propagation across screens.
class LedgerService extends ChangeNotifier {
  LedgerService(this.db);

  final DatabaseHelper db;

  bool _isLoading = false;
  bool get isLoading => _isLoading;

  AppSettings _settings = const AppSettings();
  AppSettings get settings => _settings;

  List<String> _categories = List<String>.from(AppConstants.defaultCategories);
  List<String> get categories => UnmodifiableListView(_categories);

  List<TransactionItem> _accountLedger = const [];
  double _accountBalance = AppConstants.defaultInitialBalance;

  List<TransactionItem> _cashLedger = const [];
  double _cashBalance = AppConstants.defaultCashInitialBalance;

  List<TransactionItem> _allLedger = const [];
  double _combinedBalance = AppConstants.defaultInitialBalance;

  double get accountBalance => _accountBalance;
  double get cashBalance => _cashBalance;
  double get combinedBalance => _combinedBalance;

  Future<void> initialize() async {
    await refresh();
  }

  Future<void> refresh() async {
    _isLoading = true;
    notifyListeners();
    try {
      _settings = await db.getSettings();
      _categories = await db.getCategories();
      final allRaw = await db.getAllRawTransactions(ascending: true);

      final accountRaw = allRaw.where((t) => t.isAccount).toList();
      final cashRaw = allRaw.where((t) => t.isCash).toList();

      final accountRes = _applyRunningBalances(accountRaw, _settings.initialBalance);
      final cashRes = _applyRunningBalances(cashRaw, _settings.cashInitialBalance);

      _accountLedger = accountRes.ledger;
      _accountBalance = accountRes.currentBalance;

      _cashLedger = cashRes.ledger;
      _cashBalance = cashRes.currentBalance;

      final merged = [..._accountLedger, ..._cashLedger]
        ..sort((a, b) {
          final dateCmp = a.transactionDate.compareTo(b.transactionDate);
          if (dateCmp != 0) return dateCmp;
          final createdCmp = (a.createdAt ?? '').compareTo(b.createdAt ?? '');
          if (createdCmp != 0) return createdCmp;
          return (a.transactionId ?? 0).compareTo(b.transactionId ?? 0);
        });

      _allLedger = merged;
      _combinedBalance = _round2(_accountBalance + _cashBalance);
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  static double _round2(double value) => double.parse(value.toStringAsFixed(2));

  static ({List<TransactionItem> ledger, double currentBalance}) _applyRunningBalances(
    List<TransactionItem> rawTxs,
    double startingBalance,
  ) {
    var running = startingBalance;
    final processed = <TransactionItem>[];
    for (var i = 0; i < rawTxs.length; i++) {
      final tx = rawTxs[i];
      final prev = _round2(running);
      final net = tx.isCredit ? _round2(running + tx.amount) : _round2(running - tx.amount);
      running = net;
      processed.add(
        tx.copyWith(
          sNo: i + 1,
          previousBalance: prev,
          netBalance: net,
        ),
      );
    }
    return (ledger: processed, currentBalance: _round2(running));
  }

  List<TransactionItem> getLedger({String source = AppConstants.sourceAccount}) {
    final norm = source.trim().toLowerCase();
    if (norm == 'cash') return UnmodifiableListView(_cashLedger);
    if (norm == 'all') return UnmodifiableListView(_allLedger);
    return UnmodifiableListView(_accountLedger);
  }

  double getCurrentBalance({String source = AppConstants.sourceAccount}) {
    final norm = source.trim().toLowerCase();
    if (norm == 'cash') return _cashBalance;
    if (norm == 'all') return _combinedBalance;
    return _accountBalance;
  }

  DashboardSummary getSummary({String source = AppConstants.sourceAccount}) {
    final norm = source.trim().toLowerCase();
    final txs = getLedger(source: source);
    final currentBal = getCurrentBalance(source: source);
    final double initBal;
    if (norm == 'cash') {
      initBal = _settings.cashInitialBalance;
    } else if (norm == 'all') {
      initBal = _round2(_settings.initialBalance + _settings.cashInitialBalance);
    } else {
      initBal = _settings.initialBalance;
    }

    var totalCredits = 0.0;
    var totalDebits = 0.0;
    var personalExpenses = 0.0;
    var familyExpenses = 0.0;
    var grandparentsExpenses = 0.0;
    final categoryTotals = <String, double>{};

    for (final t in txs) {
      if (t.isCredit) {
        totalCredits += t.amount;
      } else {
        totalDebits += t.amount;
        categoryTotals[t.category] = (categoryTotals[t.category] ?? 0.0) + t.amount;
        if (t.isPersonal) {
          personalExpenses += t.amount;
        } else if (t.isFamily) {
          familyExpenses += t.amount;
        } else if (t.isGrandparentsFamily) {
          grandparentsExpenses += t.amount;
        }
      }
    }

    final sortedEntries = categoryTotals.entries.toList()
      ..sort((a, b) => b.value.compareTo(a.value));
    final sortedCategories = <String, double>{
      for (final e in sortedEntries) e.key: _round2(e.value),
    };
    final top = sortedEntries.isEmpty ? null : sortedEntries.first;

    return DashboardSummary(
      initialBalance: _round2(initBal),
      totalCredits: _round2(totalCredits),
      totalDebits: _round2(totalDebits),
      currentNetBalance: _round2(currentBal),
      totalPersonalExpenses: _round2(personalExpenses),
      totalFamilyExpenses: _round2(familyExpenses),
      totalGrandparentsExpenses: _round2(grandparentsExpenses),
      categoryExpenses: sortedCategories,
      topCategoryName: top?.key ?? 'None',
      topCategoryAmount: _round2(top?.value ?? 0.0),
      totalTransactions: txs.length,
      currency: _settings.currency,
    );
  }

  List<TransactionItem> filterTransactions({
    String source = 'All',
    String searchQuery = '',
    String transactionType = 'All',
    String paymentType = 'All',
    String category = 'All',
    bool newestFirst = true,
  }) {
    final base = getLedger(source: source);
    final q = searchQuery.trim().toLowerCase();

    final filtered = base.where((t) {
      if (q.isNotEmpty) {
        final matchesPurpose = t.purpose.toLowerCase().contains(q);
        final matchesCategory = t.category.toLowerCase().contains(q);
        final matchesAmount = t.amount.toStringAsFixed(2).contains(q);
        if (!matchesPurpose && !matchesCategory && !matchesAmount) return false;
      }
      if (transactionType != 'All' &&
          t.transactionType.toLowerCase() != transactionType.toLowerCase()) {
        return false;
      }
      if (paymentType != 'All' &&
          t.paymentType.toLowerCase() != paymentType.toLowerCase()) {
        return false;
      }
      if (category != 'All' && t.category.toLowerCase() != category.toLowerCase()) {
        return false;
      }
      return true;
    }).toList();

    return newestFirst ? filtered.reversed.toList() : filtered;
  }

  Future<int> addTransaction(TransactionItem tx) async {
    if (tx.previousBalance != null) {
      final existing = await db.getAllRawTransactions(source: tx.source);
      if (existing.isEmpty) {
        final id = await db.insertTransaction(tx);
        if (tx.isCash) {
          await db.updateCashInitialBalance(_round2(tx.previousBalance!));
        } else {
          await db.updateInitialBalance(_round2(tx.previousBalance!));
        }
        await refresh();
        return id;
      }
    }
    final id = await db.insertTransaction(tx);
    await refresh();
    return id;
  }

  Future<bool> updateTransaction(TransactionItem tx) async {
    final ok = await db.updateTransaction(tx);
    await refresh();
    return ok;
  }

  Future<bool> deleteTransaction(int id) async {
    final ok = await db.deleteTransaction(id);
    await refresh();
    return ok;
  }

  Future<void> updateInitialBalance(double value) async {
    await db.updateInitialBalance(value);
    await refresh();
  }

  Future<void> updateCashInitialBalance(double value) async {
    await db.updateCashInitialBalance(value);
    await refresh();
  }

  Future<void> toggleTheme() async {
    final next = _settings.isDarkTheme ? 'light' : 'dark';
    await db.updateTheme(next);
    await refresh();
  }

  Future<String> addCategory(String name) async {
    final added = await db.addCategory(name);
    await refresh();
    return added;
  }

  Future<bool> deleteCategory(String name) async {
    final deleted = await db.deleteCategory(name);
    await refresh();
    return deleted;
  }
}

import 'dart:collection';

import 'package:flutter/foundation.dart';
import 'package:intl/intl.dart';

import '../config/app_constants.dart';
import '../data/expense_repository.dart';
import '../models/app_settings.dart';
import '../models/transaction_item.dart';
import '../utils/smart_categorizer.dart';

class MonthlyMetric {
  const MonthlyMetric({
    required this.key,
    required this.label,
    required this.income,
    required this.spent,
  });

  final String key;
  final String label;
  final double income;
  final double spent;
}

class CategoryShare {
  const CategoryShare({
    required this.name,
    required this.amount,
    required this.percentage,
  });

  final String name;
  final double amount;
  final double percentage;
}

class PaymentShare {
  const PaymentShare({
    required this.name,
    required this.spent,
    required this.income,
    required this.percentage,
  });

  final String name;
  final double spent;
  final double income;
  final double percentage;
}

class AnalyticsSnapshot {
  const AnalyticsSnapshot({
    required this.totalIncome,
    required this.totalSpent,
    required this.netSaved,
    required this.transactionCount,
    required this.categories,
    required this.paymentTypes,
    required this.monthlySeries,
    required this.bankSpent,
    required this.bankIncome,
    required this.cashSpent,
    required this.cashIncome,
    required this.currency,
  });

  final double totalIncome;
  final double totalSpent;
  final double netSaved;
  final int transactionCount;
  final List<CategoryShare> categories;
  final List<PaymentShare> paymentTypes;
  final List<MonthlyMetric> monthlySeries;
  final double bankSpent;
  final double bankIncome;
  final double cashSpent;
  final double cashIncome;
  final String currency;
}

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

  final ExpenseRepository db;
  final SmartCategorizer _categorizer = SmartCategorizer();
  Set<String> _categorySet = AppConstants.defaultCategories.toSet();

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

  /// Suggests (category, paymentType) using O(1) token lookup & past history learning.
  CategorizationResult? suggestCategorization(String purpose) {
    return _categorizer.infer(purpose, availableCategories: _categorySet);
  }

  Future<void> initialize() async {
    await refresh();
  }

  Future<void> refresh() async {
    _isLoading = true;
    try {
      _settings = await db.getSettings();
      _categories = await db.getCategories();
      _categorySet = _categories.toSet();
      final allRaw = await db.getAllRawTransactions(ascending: true);
      _categorizer.trainFromHistory(allRaw);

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
    String? monthKey,
    String? fromDate,
    String? toDate,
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
      if (monthKey != null &&
          monthKey.isNotEmpty &&
          !t.transactionDate.startsWith(monthKey)) {
        return false;
      }
      if (fromDate != null &&
          fromDate.isNotEmpty &&
          t.transactionDate.compareTo(fromDate) < 0) {
        return false;
      }
      if (toDate != null &&
          toDate.isNotEmpty &&
          t.transactionDate.compareTo(toDate) > 0) {
        return false;
      }
      return true;
    }).toList();

    return newestFirst ? filtered.reversed.toList() : filtered;
  }

  List<String> getAvailableMonths({String source = 'All'}) {
    final txs = getLedger(source: source);
    final months = txs
        .where((t) => t.transactionDate.length >= 7)
        .map((t) => t.transactionDate.substring(0, 7))
        .toSet()
        .toList()
      ..sort((a, b) => b.compareTo(a));
    final currentMonth = DateFormat('yyyy-MM').format(DateTime.now());
    if (!months.contains(currentMonth)) {
      months.insert(0, currentMonth);
    }
    return months;
  }

  List<String> getAvailableYears({String source = 'All'}) {
    final txs = getLedger(source: source);
    final years = txs
        .where((t) => t.transactionDate.length >= 4)
        .map((t) => t.transactionDate.substring(0, 4))
        .toSet()
        .toList()
      ..sort((a, b) => b.compareTo(a));
    final currentYear = DateFormat('yyyy').format(DateTime.now());
    if (!years.contains(currentYear)) {
      years.insert(0, currentYear);
    }
    return years;
  }

  /// Computes category shares, payment-type breakdown, and monthly trends for Analytics.
  AnalyticsSnapshot getAnalytics({
    String source = 'All',
    String periodMode = 'all', // 'all', 'monthly', 'yearly'
    String? periodValue,
  }) {
    final base = getLedger(source: source);
    final filtered = base.where((t) {
      if (periodMode == 'monthly' && periodValue != null) {
        return t.transactionDate.startsWith(periodValue);
      }
      if (periodMode == 'yearly' && periodValue != null) {
        return t.transactionDate.startsWith(periodValue);
      }
      return true;
    }).toList();

    var totalIncome = 0.0;
    var totalSpent = 0.0;
    var bankSpent = 0.0;
    var bankIncome = 0.0;
    var cashSpent = 0.0;
    var cashIncome = 0.0;

    final catMap = <String, double>{};
    final paySpent = <String, double>{for (final p in AppConstants.paymentTypes) p: 0.0};
    final payIncome = <String, double>{for (final p in AppConstants.paymentTypes) p: 0.0};
    final monthIncome = <String, double>{};
    final monthSpent = <String, double>{};

    for (final t in filtered) {
      final monthKey = t.transactionDate.length >= 7 ? t.transactionDate.substring(0, 7) : '';
      if (t.isCredit) {
        totalIncome += t.amount;
        payIncome[t.paymentType] = (payIncome[t.paymentType] ?? 0.0) + t.amount;
        if (t.isCash) {
          cashIncome += t.amount;
        } else {
          bankIncome += t.amount;
        }
        if (monthKey.isNotEmpty) {
          monthIncome[monthKey] = (monthIncome[monthKey] ?? 0.0) + t.amount;
        }
      } else {
        totalSpent += t.amount;
        catMap[t.category] = (catMap[t.category] ?? 0.0) + t.amount;
        paySpent[t.paymentType] = (paySpent[t.paymentType] ?? 0.0) + t.amount;
        if (t.isCash) {
          cashSpent += t.amount;
        } else {
          bankSpent += t.amount;
        }
        if (monthKey.isNotEmpty) {
          monthSpent[monthKey] = (monthSpent[monthKey] ?? 0.0) + t.amount;
        }
      }
    }

    final sortedCats = catMap.entries.toList()..sort((a, b) => b.value.compareTo(a.value));
    final categoryShares = sortedCats
        .map(
          (e) => CategoryShare(
            name: e.key,
            amount: _round2(e.value),
            percentage: totalSpent > 0 ? _round2((e.value / totalSpent) * 100) : 0.0,
          ),
        )
        .toList();

    final paymentShares = AppConstants.paymentTypes
        .map(
          (p) => PaymentShare(
            name: p,
            spent: _round2(paySpent[p] ?? 0.0),
            income: _round2(payIncome[p] ?? 0.0),
            percentage: totalSpent > 0 ? _round2(((paySpent[p] ?? 0.0) / totalSpent) * 100) : 0.0,
          ),
        )
        .toList();

    final allMonthKeys = {...monthIncome.keys, ...monthSpent.keys}.toList()..sort();
    final recentMonthKeys = allMonthKeys.length > 6
        ? allMonthKeys.sublist(allMonthKeys.length - 6)
        : allMonthKeys;

    final monthlySeries = recentMonthKeys.map((k) {
      String label = k;
      try {
        label = DateFormat('MMM').format(DateTime.parse('$k-01'));
      } catch (_) {}
      return MonthlyMetric(
        key: k,
        label: label,
        income: _round2(monthIncome[k] ?? 0.0),
        spent: _round2(monthSpent[k] ?? 0.0),
      );
    }).toList();

    return AnalyticsSnapshot(
      totalIncome: _round2(totalIncome),
      totalSpent: _round2(totalSpent),
      netSaved: _round2(totalIncome - totalSpent),
      transactionCount: filtered.length,
      categories: categoryShares,
      paymentTypes: paymentShares,
      monthlySeries: monthlySeries,
      bankSpent: _round2(bankSpent),
      bankIncome: _round2(bankIncome),
      cashSpent: _round2(cashSpent),
      cashIncome: _round2(cashIncome),
      currency: _settings.currency,
    );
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

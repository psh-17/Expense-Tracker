import 'dart:convert';
import 'dart:io';

import 'package:csv/csv.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';

import '../config/app_constants.dart';
import '../models/transaction_item.dart';
import '../utils/formatters.dart';
import 'ledger_service.dart';

/// Handles desktop-compatible `.db`, `.json`, and `.csv` export and import/restore.
class SyncExportService {
  SyncExportService(this.ledgerService);

  final LedgerService ledgerService;

  Future<Directory> _getExportDir() async {
    final tempDir = await getTemporaryDirectory();
    final exportDir = Directory(p.join(tempDir.path, 'expense_tracker_exports'));
    if (!await exportDir.exists()) {
      await exportDir.create(recursive: true);
    }
    return exportDir;
  }

  /// Creates a clean checkpointed copy of the SQLite `.db` file ready for desktop restore.
  Future<File> createDatabaseBackupFile() async {
    final dir = await _getExportDir();
    final stamp = DateTime.now().toIso8601String().replaceAll(':', '-').split('.').first;
    final dest = p.join(dir.path, 'expense_tracker_backup_$stamp.db');
    await ledgerService.db.exportDatabaseToFile(dest);
    return File(dest);
  }

  /// Restores the active database from a `.db` file (e.g., exported from Windows Desktop).
  Future<void> restoreDatabaseFromFile(String path) async {
    await ledgerService.db.replaceDatabaseFromFile(path);
    await ledgerService.refresh();
  }

  /// Builds a JSON payload string containing settings, categories, and all transactions.
  Future<String> buildJsonExportPayload() async {
    final settings = ledgerService.settings;
    final categories = ledgerService.categories;
    final txs = ledgerService.getLedger(source: 'All');
    final payload = {
      'app': AppConstants.appName,
      'format_version': 1,
      'exported_at': DateTime.now().toIso8601String(),
      'settings': settings.toJson(),
      'categories': categories,
      'transactions': txs.map((t) => t.toJson()).toList(),
    };
    return const JsonEncoder.withIndent('  ').convert(payload);
  }

  Future<File> createJsonExportFile() async {
    final dir = await _getExportDir();
    final stamp = DateTime.now().toIso8601String().replaceAll(':', '-').split('.').first;
    final file = File(p.join(dir.path, 'expense_tracker_sync_$stamp.json'));
    final content = await buildJsonExportPayload();
    await file.writeAsString(content, encoding: utf8);
    return file;
  }

  /// Imports transactions & settings from a JSON payload string.
  /// When [replaceExisting] is false, skips transactions that match an existing record's
  /// (date, amount, type, purpose, source) signature so repeated syncs stay duplicate-free.
  Future<({int importedCount, int skippedCount})> importFromJsonString(
    String rawJson, {
    bool replaceExisting = false,
  }) async {
    final decoded = jsonDecode(rawJson);
    if (decoded is! Map<String, dynamic>) {
      throw const FormatException('Invalid JSON sync file structure.');
    }

    final rawTxs = decoded['transactions'];
    if (rawTxs is! List) {
      throw const FormatException('JSON sync file is missing a transactions list.');
    }

    final parsed = <TransactionItem>[];
    for (final entry in rawTxs) {
      if (entry is Map<String, dynamic>) {
        final item = TransactionItem.fromMap(entry);
        item.validate();
        parsed.add(item);
      }
    }

    if (replaceExisting) {
      await ledgerService.db.clearAllTransactions();
      final rawSettings = decoded['settings'];
      if (rawSettings is Map<String, dynamic>) {
        final initBal = (rawSettings['initial_balance'] as num?)?.toDouble();
        final cashBal = (rawSettings['cash_initial_balance'] as num?)?.toDouble();
        if (initBal != null) {
          await ledgerService.db.updateInitialBalance(initBal);
        }
        if (cashBal != null) {
          await ledgerService.db.updateCashInitialBalance(cashBal);
        }
      }
      final count = await ledgerService.db.insertTransactionsBulk(parsed);
      await ledgerService.refresh();
      return (importedCount: count, skippedCount: 0);
    }

    final existing = ledgerService.getLedger(source: 'All');
    final existingKeys = existing.map(_dedupKey).toSet();

    final toInsert = <TransactionItem>[];
    var skipped = 0;
    for (final tx in parsed) {
      final key = _dedupKey(tx);
      if (existingKeys.contains(key)) {
        skipped++;
      } else {
        existingKeys.add(key);
        toInsert.add(tx);
      }
    }

    final inserted = await ledgerService.db.insertTransactionsBulk(toInsert);
    await ledgerService.refresh();
    return (importedCount: inserted, skippedCount: skipped);
  }

  /// Builds UTF-8 CSV matching Desktop `ExportService.export_to_csv` columns (+ Source column).
  String buildCsvContent({String source = 'All'}) {
    final txs = ledgerService.getLedger(source: source);
    final summary = ledgerService.getSummary(source: source);
    final rows = <List<dynamic>>[
      ['# Personal & Family Expense Tracker Ledger ($source)'],
      ['# Exported At: ${DateTime.now().toIso8601String()}'],
      ['# Initial Balance: ${summary.initialBalance.toStringAsFixed(2)}'],
      [],
      [
        'S.No',
        'Date',
        'Amount (₹)',
        'Credit/Debit',
        'Purpose',
        'Type of Payment',
        'Category',
        'Source',
        'Previous Balance (₹)',
        'Net Balance (₹)',
        'Value Date',
        'Reference No',
      ],
      for (final tx in txs)
        [
          tx.sNo ?? '',
          tx.transactionDate,
          tx.amount.toStringAsFixed(2),
          tx.transactionType,
          tx.purpose,
          tx.paymentType,
          tx.category,
          tx.source,
          (tx.previousBalance ?? 0.0).toStringAsFixed(2),
          (tx.netBalance ?? 0.0).toStringAsFixed(2),
          tx.valueDate ?? '',
          tx.referenceNumber ?? '',
        ],
    ];
    return '\uFEFF${csv.encode(rows)}';
  }

  Future<File> createCsvExportFile({String source = 'All'}) async {
    final dir = await _getExportDir();
    final stamp = DateTime.now().toIso8601String().replaceAll(':', '-').split('.').first;
    final file = File(p.join(dir.path, 'expense_tracker_${source.toLowerCase()}_$stamp.csv'));
    await file.writeAsString(buildCsvContent(source: source), encoding: utf8);
    return file;
  }

  /// Imports transactions from a CSV string (supports Desktop-exported CSVs and mobile CSVs).
  Future<({int importedCount, int skippedCount})> importFromCsvString(String rawCsv) async {
    final cleaned = rawCsv.replaceFirst('\uFEFF', '');
    final lines = const LineSplitter()
        .convert(cleaned)
        .where((line) => line.trim().isNotEmpty && !line.trimLeft().startsWith('#'))
        .join('\n');

    if (lines.trim().isEmpty) {
      throw const FormatException('CSV file does not contain any transaction rows.');
    }

    final rows = csv.decode(lines);
    if (rows.length < 2) {
      throw const FormatException('CSV file must include a header row and at least one transaction.');
    }

    final headers = rows.first.map((h) => h.toString().trim().toLowerCase()).toList();
    int colIndex(List<String> candidates) {
      for (final c in candidates) {
        final idx = headers.indexWhere((h) => h == c || h.startsWith(c));
        if (idx >= 0) return idx;
      }
      return -1;
    }

    final dateIdx = colIndex(['date', 'transaction date', 'transaction_date']);
    final amountIdx = colIndex(['amount', 'amount (₹)']);
    final typeIdx = colIndex(['credit/debit', 'type', 'transaction_type']);
    final purposeIdx = colIndex(['purpose', 'description', 'narration']);
    final paymentIdx = colIndex(['type of payment', 'payment_type', 'payment type']);
    final categoryIdx = colIndex(['category']);
    final sourceIdx = colIndex(['source', 'wallet']);
    final valueDateIdx = colIndex(['value date', 'value_date']);
    final refIdx = colIndex(['reference no', 'reference_number', 'reference']);

    if (dateIdx < 0 || amountIdx < 0 || purposeIdx < 0) {
      throw const FormatException(
        'CSV header must include Date, Amount, and Purpose columns.',
      );
    }

    final existingKeys = ledgerService.getLedger(source: 'All').map(_dedupKey).toSet();
    final toInsert = <TransactionItem>[];
    var skipped = 0;

    for (var i = 1; i < rows.length; i++) {
      final row = rows[i];
      if (row.length <= dateIdx || row.length <= amountIdx || row.length <= purposeIdx) {
        continue;
      }
      final rawDate = row[dateIdx].toString().trim();
      final isoDate = _normalizeDate(rawDate);
      if (isoDate == null) continue;

      final rawAmount = row[amountIdx]
          .toString()
          .replaceAll('₹', '')
          .replaceAll(',', '')
          .trim();
      final amount = double.tryParse(rawAmount);
      if (amount == null || amount <= 0) continue;

      final purpose = row[purposeIdx].toString().trim();
      if (purpose.isEmpty) continue;

      final rawType = typeIdx >= 0 && typeIdx < row.length
          ? row[typeIdx].toString().trim()
          : AppConstants.typeDebit;
      final txType = rawType.toLowerCase() == 'credit'
          ? AppConstants.typeCredit
          : AppConstants.typeDebit;

      final rawPay = paymentIdx >= 0 && paymentIdx < row.length
          ? row[paymentIdx].toString().trim()
          : AppConstants.paymentPersonal;
      final paymentType = AppConstants.paymentTypes.firstWhere(
        (p) => p.toLowerCase() == rawPay.toLowerCase(),
        orElse: () => AppConstants.paymentPersonal,
      );

      final rawCat = categoryIdx >= 0 && categoryIdx < row.length
          ? row[categoryIdx].toString().trim()
          : '';
      final category = rawCat.isNotEmpty ? rawCat : AppConstants.defaultCategory;

      final rawSource = sourceIdx >= 0 && sourceIdx < row.length
          ? row[sourceIdx].toString().trim()
          : AppConstants.sourceAccount;
      final source = rawSource.toLowerCase() == 'cash'
          ? AppConstants.sourceCash
          : AppConstants.sourceAccount;

      final valueDate = valueDateIdx >= 0 && valueDateIdx < row.length
          ? _normalizeDate(row[valueDateIdx].toString().trim())
          : null;
      final refNo = refIdx >= 0 && refIdx < row.length
          ? row[refIdx].toString().trim()
          : null;

      final item = TransactionItem(
        transactionDate: isoDate,
        amount: amount,
        transactionType: txType,
        purpose: purpose,
        paymentType: paymentType,
        category: category,
        source: source,
        valueDate: valueDate,
        referenceNumber: (refNo != null && refNo.isNotEmpty) ? refNo : null,
      );
      final key = _dedupKey(item);
      if (existingKeys.contains(key)) {
        skipped++;
      } else {
        existingKeys.add(key);
        toInsert.add(item);
      }
    }

    final inserted = await ledgerService.db.insertTransactionsBulk(toInsert);
    await ledgerService.refresh();
    return (importedCount: inserted, skippedCount: skipped);
  }

  static String? _normalizeDate(String raw) {
    final trimmed = raw.trim();
    if (trimmed.isEmpty) return null;
    if (RegExp(r'^\d{4}-\d{2}-\d{2}$').hasMatch(trimmed)) {
      return DateTime.tryParse(trimmed) != null ? trimmed : null;
    }
    final dmy = RegExp(r'^(\d{1,2})[-/](\d{1,2})[-/](\d{4})$').firstMatch(trimmed);
    if (dmy != null) {
      final d = int.parse(dmy.group(1)!);
      final m = int.parse(dmy.group(2)!);
      final y = int.parse(dmy.group(3)!);
      final dt = DateTime.tryParse('$y-${m.toString().padLeft(2, '0')}-${d.toString().padLeft(2, '0')}');
      if (dt != null) return AppFormatters.toIsoDate(dt);
    }
    return null;
  }

  static String _dedupKey(TransactionItem tx) =>
      '${tx.transactionDate}|${tx.amount.toStringAsFixed(2)}|${tx.transactionType.toLowerCase()}|${tx.purpose.trim().toLowerCase()}|${tx.source.toLowerCase()}';
}

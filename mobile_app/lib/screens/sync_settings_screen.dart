import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';
import 'package:share_plus/share_plus.dart';

import '../config/app_constants.dart';
import '../services/ledger_service.dart';
import '../services/sync_export_service.dart';
import '../utils/formatters.dart';

/// Backup, desktop sync (.db / .json / .csv), initial balances, categories, and theme settings.
class SyncSettingsScreen extends StatefulWidget {
  const SyncSettingsScreen({
    super.key,
    required this.ledgerService,
    required this.syncService,
  });

  final LedgerService ledgerService;
  final SyncExportService syncService;

  @override
  State<SyncSettingsScreen> createState() => _SyncSettingsScreenState();
}

class _SyncSettingsScreenState extends State<SyncSettingsScreen> {
  bool _busy = false;

  void _showSnack(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(message)),
    );
  }

  Future<void> _runAction(Future<void> Function() action) async {
    if (_busy) return;
    setState(() => _busy = true);
    try {
      await action();
    } catch (e) {
      _showSnack('Operation failed: $e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _exportDb() async {
    await _runAction(() async {
      final file = await widget.syncService.createDatabaseBackupFile();
      await SharePlus.instance.share(
        ShareParams(
          files: [XFile(file.path)],
          text: 'Expense Tracker SQLite backup (.db)',
        ),
      );
      _showSnack('SQLite backup ready: ${file.uri.pathSegments.last}');
    });
  }

  Future<void> _restoreDb() async {
    await _runAction(() async {
      final picked = await FilePicker.pickFile(
        dialogTitle: 'Select Desktop/Mobile expense_tracker.db',
        type: FileType.any,
      );
      if (picked == null || picked.path == null) return;
      if (!picked.path!.toLowerCase().endsWith('.db')) {
        _showSnack('Please select a .db SQLite backup file.');
        return;
      }

      if (!mounted) return;
      final confirmed = await showDialog<bool>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: const Text('Restore SQLite Database'),
          content: const Text(
            'This will replace your current mobile transactions and balances with the selected .db file. A safety .bak copy will be created first.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx, false),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(ctx, true),
              child: const Text('Restore'),
            ),
          ],
        ),
      );
      if (confirmed != true) return;

      await widget.syncService.restoreDatabaseFromFile(picked.path!);
      _showSnack('Database restored successfully.');
    });
  }

  Future<void> _exportJson() async {
    await _runAction(() async {
      final file = await widget.syncService.createJsonExportFile();
      await SharePlus.instance.share(
        ShareParams(
          files: [XFile(file.path)],
          text: 'Expense Tracker JSON sync file',
        ),
      );
      _showSnack('JSON sync file ready.');
    });
  }

  Future<void> _importJson() async {
    await _runAction(() async {
      final picked = await FilePicker.pickFile(
        dialogTitle: 'Select JSON sync file',
        type: FileType.custom,
        allowedExtensions: ['json'],
      );
      if (picked == null || picked.path == null) return;

      if (!mounted) return;
      final replace = await showDialog<bool>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: const Text('Import JSON Sync'),
          content: const Text(
            'Merge new transactions without duplicates, or replace all mobile data?',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text('Cancel'),
            ),
            OutlinedButton(
              onPressed: () => Navigator.pop(ctx, true),
              child: const Text('Replace All'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(ctx, false),
              child: const Text('Merge'),
            ),
          ],
        ),
      );
      if (replace == null) return;

      final content = await File(picked.path!).readAsString();
      final res = await widget.syncService.importFromJsonString(
        content,
        replaceExisting: replace,
      );
      _showSnack('Imported ${res.importedCount} transaction(s), skipped ${res.skippedCount}.');
    });
  }

  Future<void> _exportCsv() async {
    await _runAction(() async {
      final file = await widget.syncService.createCsvExportFile(source: 'All');
      await SharePlus.instance.share(
        ShareParams(
          files: [XFile(file.path)],
          text: 'Expense Tracker CSV ledger',
        ),
      );
      _showSnack('CSV ledger exported.');
    });
  }

  Future<void> _importCsv() async {
    await _runAction(() async {
      final picked = await FilePicker.pickFile(
        dialogTitle: 'Select Desktop/Mobile CSV file',
        type: FileType.custom,
        allowedExtensions: ['csv'],
      );
      if (picked == null || picked.path == null) return;

      final content = await File(picked.path!).readAsString();
      final res = await widget.syncService.importFromCsvString(content);
      _showSnack('Imported ${res.importedCount} row(s), skipped ${res.skippedCount} duplicate(s).');
    });
  }

  Future<void> _editBalance({required bool isCash}) async {
    final current = isCash
        ? widget.ledgerService.settings.cashInitialBalance
        : widget.ledgerService.settings.initialBalance;
    final ctrl = TextEditingController(text: current.toStringAsFixed(2));
    final value = await showDialog<double>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(isCash ? 'Cash Initial Balance' : 'Account Initial Balance'),
        content: TextField(
          controller: ctrl,
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          autofocus: true,
          decoration: InputDecoration(
            prefixText: '${widget.ledgerService.settings.currency} ',
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () {
              final v = double.tryParse(ctrl.text.replaceAll(',', '').trim());
              if (v != null) Navigator.pop(ctx, v);
            },
            child: const Text('Save'),
          ),
        ],
      ),
    );
    ctrl.dispose();
    if (value != null) {
      if (isCash) {
        await widget.ledgerService.updateCashInitialBalance(value);
      } else {
        await widget.ledgerService.updateInitialBalance(value);
      }
      _showSnack('Initial balance updated.');
    }
  }

  Future<void> _manageCategories() async {
    final ctrl = TextEditingController();
    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) {
          return AlertDialog(
            title: const Text('Manage Categories'),
            content: SizedBox(
              width: double.maxFinite,
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: ctrl,
                          textCapitalization: TextCapitalization.words,
                          decoration: const InputDecoration(
                            hintText: 'Add custom category',
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      FilledButton(
                        onPressed: () async {
                          try {
                            await widget.ledgerService.addCategory(ctrl.text);
                            ctrl.clear();
                            setDialogState(() {});
                          } catch (e) {
                            _showSnack(e.toString());
                          }
                        },
                        child: const Text('Add'),
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  Flexible(
                    child: FutureBuilder(
                      future: widget.ledgerService.db.getCategoryRecords(),
                      builder: (_, snap) {
                        final recs = snap.data ?? [];
                        return ListView.builder(
                          shrinkWrap: true,
                          itemCount: recs.length,
                          itemBuilder: (_, idx) {
                            final r = recs[idx];
                            return ListTile(
                              dense: true,
                              title: Text(r.name),
                              subtitle: Text('${r.txCount} transaction(s)'),
                              trailing: r.isDefault
                                  ? const Chip(label: Text('Default'))
                                  : IconButton(
                                      icon: const Icon(Icons.delete_outline),
                                      onPressed: () async {
                                        await widget.ledgerService.deleteCategory(r.name);
                                        setDialogState(() {});
                                      },
                                    ),
                            );
                          },
                        );
                      },
                    ),
                  ),
                ],
              ),
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(ctx),
                child: const Text('Done'),
              ),
            ],
          );
        },
      ),
    );
    ctrl.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final settings = widget.ledgerService.settings;
    final currency = settings.currency;

    return ListView(
      padding: const EdgeInsets.fromLTRB(12, 12, 12, 92),
      children: [
        if (_busy) const LinearProgressIndicator(),
        Padding(
          padding: const EdgeInsets.fromLTRB(4, 4, 4, 8),
          child: Text(
            'Desktop Sync & Backup (Offline-First)',
            style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800),
          ),
        ),
        Card(
          child: Column(
            children: [
              ListTile(
                leading: const Icon(Icons.storage_outlined),
                title: const Text('Export SQLite Database (.db)'),
                subtitle: const Text('100% compatible with Windows Desktop Restore Backup'),
                trailing: const Icon(Icons.share_outlined),
                onTap: _exportDb,
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.restore_outlined),
                title: const Text('Import / Restore Database (.db)'),
                subtitle: const Text('Load expense_tracker.db from your Windows PC'),
                trailing: const Icon(Icons.folder_open_outlined),
                onTap: _restoreDb,
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.data_object_outlined),
                title: const Text('Export JSON Sync File'),
                subtitle: const Text('Share portable JSON snapshot with settings & entries'),
                trailing: const Icon(Icons.share_outlined),
                onTap: _exportJson,
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.merge_type_outlined),
                title: const Text('Import JSON Sync File'),
                subtitle: const Text('Merge new entries without duplicates or replace all'),
                trailing: const Icon(Icons.folder_open_outlined),
                onTap: _importJson,
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.table_chart_outlined),
                title: const Text('Export Ledger as CSV'),
                subtitle: const Text('Spreadsheet-ready UTF-8 CSV with running balances'),
                trailing: const Icon(Icons.share_outlined),
                onTap: _exportCsv,
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.upload_file_outlined),
                title: const Text('Import CSV Ledger'),
                subtitle: const Text('Import transactions exported from Windows Desktop'),
                trailing: const Icon(Icons.folder_open_outlined),
                onTap: _importCsv,
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),
        Padding(
          padding: const EdgeInsets.fromLTRB(4, 4, 4, 8),
          child: Text(
            'Ledger Configuration & Appearance',
            style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800),
          ),
        ),
        Card(
          child: Column(
            children: [
              ListTile(
                leading: const Icon(Icons.account_balance_outlined),
                title: const Text('Account Initial Balance'),
                trailing: Text(
                  AppFormatters.formatCurrency(settings.initialBalance, symbol: currency),
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
                onTap: () => _editBalance(isCash: false),
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.payments_outlined),
                title: const Text('Cash Wallet Initial Balance'),
                trailing: Text(
                  AppFormatters.formatCurrency(settings.cashInitialBalance, symbol: currency),
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
                onTap: () => _editBalance(isCash: true),
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.category_outlined),
                title: const Text('Categories'),
                subtitle: Text('${widget.ledgerService.categories.length} active categories'),
                trailing: const Icon(Icons.chevron_right),
                onTap: _manageCategories,
              ),
              const Divider(height: 1),
              SwitchListTile(
                secondary: Icon(
                  settings.isDarkTheme ? Icons.dark_mode_outlined : Icons.light_mode_outlined,
                ),
                title: const Text('Dark Mode'),
                subtitle: Text(settings.isDarkTheme ? 'Dark theme active' : 'Light theme active'),
                value: settings.isDarkTheme,
                onChanged: (_) => widget.ledgerService.toggleTheme(),
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Row(
              children: [
                Image.asset(
                  'assets/icon.png',
                  width: 40,
                  height: 40,
                  errorBuilder: (_, _, _) => const Icon(Icons.account_balance_wallet, size: 36),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        AppConstants.appName,
                        style: Theme.of(context).textTheme.titleSmall?.copyWith(
                              fontWeight: FontWeight.w800,
                            ),
                      ),
                      Text(
                        'Mobile Companion v${AppConstants.appVersion} • Offline SQLite',
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

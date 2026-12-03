import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../config/app_constants.dart';
import '../services/ledger_service.dart';
import '../services/sync_export_helper.dart';
import '../services/sync_export_service.dart';
import '../utils/formatters.dart';
import '../widgets/prompt_dialogs.dart';

/// Clean, plain-English More / Settings & Backup screen.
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

  Future<void> _savePrimaryBackup() async {
    if (widget.syncService.supportsSqliteBackup) {
      await _runAction(() async {
        final filename = await widget.syncService.exportAndShareDatabaseBackup();
        _showSnack('Backup saved: $filename');
      });
    } else {
      await _exportJson();
    }
  }

  Future<void> _restorePrimaryBackup() async {
    if (widget.syncService.supportsSqliteBackup) {
      await _restoreDb();
    } else {
      await _importJson();
    }
  }

  Future<void> _restoreDb() async {
    await _runAction(() async {
      final picked = await FilePicker.pickFile(
        dialogTitle: 'Select expense_tracker.db backup',
        type: FileType.any,
      );
      if (picked == null || picked.path == null) return;
      if (!picked.path!.toLowerCase().endsWith('.db')) {
        _showSnack('Please select a .db backup file.');
        return;
      }

      if (!mounted) return;
      final confirmed = await showDialog<bool>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: const Text('Restore Backup'),
          content: const Text(
            'This replaces your current mobile data with the selected .db backup file.',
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
      _showSnack('Backup restored successfully.');
    });
  }

  Future<void> _exportJson() async {
    await _runAction(() async {
      final filename = await widget.syncService.exportAndShareJson();
      _showSnack('Backup saved: $filename');
    });
  }

  Future<void> _importJson() async {
    await _runAction(() async {
      final picked = await FilePicker.pickFile(
        dialogTitle: 'Select JSON backup file',
        type: FileType.custom,
        allowedExtensions: ['json'],
      );
      if (picked == null) return;

      if (!mounted) return;
      final replace = await showDialog<bool>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: const Text('Import Backup'),
          content: const Text(
            'Add new entries without duplicates, or replace everything?',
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

      final content = await readPickedPlatformFileAsString(picked);
      final res = await widget.syncService.importFromJsonString(
        content,
        replaceExisting: replace,
      );
      _showSnack('Added ${res.importedCount} entry(ies), skipped ${res.skippedCount}.');
    });
  }

  Future<void> _exportCsv() async {
    await _runAction(() async {
      final filename = await widget.syncService.exportAndShareCsv(source: 'All');
      _showSnack('Spreadsheet saved: $filename');
    });
  }

  Future<void> _importCsv() async {
    await _runAction(() async {
      final picked = await FilePicker.pickFile(
        dialogTitle: 'Select CSV file',
        type: FileType.custom,
        allowedExtensions: ['csv'],
      );
      if (picked == null) return;

      final content = await readPickedPlatformFileAsString(picked);
      final res = await widget.syncService.importFromCsvString(content);
      _showSnack('Imported ${res.importedCount} row(s), skipped ${res.skippedCount} duplicate(s).');
    });
  }

  Future<void> _editBalance({required bool isCash}) async {
    final current = isCash
        ? widget.ledgerService.settings.cashInitialBalance
        : widget.ledgerService.settings.initialBalance;
    final value = await AmountPromptDialog.show(
      context,
      title: isCash ? 'Starting Cash Balance' : 'Starting Bank Balance',
      initialValue: current,
      currencySymbol: widget.ledgerService.settings.currency,
    );
    if (value != null) {
      if (isCash) {
        await widget.ledgerService.updateCashInitialBalance(value);
      } else {
        await widget.ledgerService.updateInitialBalance(value);
      }
      _showSnack('Starting balance updated.');
    }
  }

  Future<void> _manageCategories() async {
    await showDialog<void>(
      context: context,
      builder: (_) => _ManageCategoriesDialog(
        ledgerService: widget.ledgerService,
        onError: _showSnack,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final settings = widget.ledgerService.settings;
    final currency = settings.currency;
    final hasSqlite = widget.syncService.supportsSqliteBackup;

    return ListView(
      padding: const EdgeInsets.fromLTRB(12, 12, 12, 88),
      children: [
        if (_busy) const LinearProgressIndicator(),
        Padding(
          padding: const EdgeInsets.fromLTRB(4, 4, 4, 8),
          child: Text(
            'General',
            style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800),
          ),
        ),
        Card(
          child: Column(
            children: [
              ListTile(
                leading: const Icon(Icons.account_balance_outlined),
                title: const Text('Starting Bank Balance'),
                trailing: Text(
                  AppFormatters.formatCurrency(settings.initialBalance, symbol: currency),
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
                onTap: () => _editBalance(isCash: false),
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.payments_outlined),
                title: const Text('Starting Cash Balance'),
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
                subtitle: Text('${widget.ledgerService.categories.length} categories'),
                trailing: const Icon(Icons.chevron_right),
                onTap: _manageCategories,
              ),
              const Divider(height: 1),
              SwitchListTile(
                secondary: Icon(
                  settings.isDarkTheme ? Icons.dark_mode_outlined : Icons.light_mode_outlined,
                ),
                title: const Text('Dark Mode'),
                value: settings.isDarkTheme,
                onChanged: (_) => widget.ledgerService.toggleTheme(),
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),
        Padding(
          padding: const EdgeInsets.fromLTRB(4, 4, 4, 8),
          child: Text(
            'Backup & Desktop Sync',
            style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800),
          ),
        ),
        Card(
          child: Column(
            children: [
              ListTile(
                leading: const Icon(Icons.backup_outlined),
                title: const Text('Save Backup'),
                subtitle: Text(
                  hasSqlite
                      ? 'Export .db file for Windows Desktop or safekeeping'
                      : 'Download a portable .json backup',
                ),
                trailing: const Icon(Icons.share_outlined),
                onTap: _savePrimaryBackup,
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.restore_outlined),
                title: const Text('Restore Backup'),
                subtitle: Text(
                  hasSqlite
                      ? 'Load a .db backup from your Windows PC'
                      : 'Import or merge a .json backup file',
                ),
                trailing: const Icon(Icons.folder_open_outlined),
                onTap: _restorePrimaryBackup,
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.table_chart_outlined),
                title: const Text('Export Spreadsheet (CSV)'),
                subtitle: const Text('Open in Excel or Google Sheets'),
                trailing: const Icon(Icons.download_outlined),
                onTap: _exportCsv,
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.upload_file_outlined),
                title: const Text('Import CSV'),
                subtitle: const Text('Merge rows exported from Desktop'),
                trailing: const Icon(Icons.folder_open_outlined),
                onTap: _importCsv,
              ),
              if (hasSqlite) ...[
                const Divider(height: 1),
                ExpansionTile(
                  leading: const Icon(Icons.data_object_outlined),
                  title: const Text('JSON Sync Options'),
                  children: [
                    ListTile(
                      title: const Text('Export JSON Snapshot'),
                      trailing: const Icon(Icons.share_outlined),
                      onTap: _exportJson,
                    ),
                    ListTile(
                      title: const Text('Import / Merge JSON'),
                      trailing: const Icon(Icons.folder_open_outlined),
                      onTap: _importJson,
                    ),
                  ],
                ),
              ],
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
                  width: 38,
                  height: 38,
                  errorBuilder: (_, _, _) => const Icon(Icons.account_balance_wallet, size: 34),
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
                        'v${AppConstants.appVersion} • ${hasSqlite ? "Offline SQLite" : "Browser Storage"}',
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

class _ManageCategoriesDialog extends StatefulWidget {
  const _ManageCategoriesDialog({
    required this.ledgerService,
    required this.onError,
  });

  final LedgerService ledgerService;
  final void Function(String message) onError;

  @override
  State<_ManageCategoriesDialog> createState() => _ManageCategoriesDialogState();
}

class _ManageCategoriesDialogState extends State<_ManageCategoriesDialog> {
  final _ctrl = TextEditingController();

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Categories'),
      content: SizedBox(
        width: double.maxFinite,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _ctrl,
                    textCapitalization: TextCapitalization.words,
                    decoration: const InputDecoration(
                      hintText: 'New category name',
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                FilledButton(
                  onPressed: () async {
                    try {
                      await widget.ledgerService.addCategory(_ctrl.text);
                      _ctrl.clear();
                      if (mounted) setState(() {});
                    } catch (e) {
                      widget.onError(e.toString());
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
                  if (snap.connectionState == ConnectionState.done && recs.isEmpty) {
                    return const Padding(
                      padding: EdgeInsets.symmetric(vertical: 16),
                      child: Text('No categories available. Add one above.'),
                    );
                  }
                  return ListView.builder(
                    shrinkWrap: true,
                    itemCount: recs.length,
                    itemBuilder: (_, idx) {
                      final r = recs[idx];
                      return ListTile(
                        dense: true,
                        title: Text(r.name),
                        subtitle: Text(
                          '${r.txCount} entries${r.isDefault ? " • Built-in" : ""}',
                        ),
                        trailing: IconButton(
                          icon: const Icon(Icons.delete_outline),
                          tooltip: 'Delete ${r.name}',
                          onPressed: () async {
                            await widget.ledgerService.deleteCategory(r.name);
                            if (mounted) setState(() {});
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
          onPressed: () => Navigator.pop(context),
          child: const Text('Done'),
        ),
      ],
    );
  }
}

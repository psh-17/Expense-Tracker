import 'package:material_ui/material_ui.dart';

import '../config/app_constants.dart';
import '../services/ledger_service.dart';
import '../services/sync_export_service.dart';
import 'cash_wallet_screen.dart';
import 'dashboard_screen.dart';
import 'sync_settings_screen.dart';
import 'transaction_form_sheet.dart';
import 'transactions_screen.dart';

/// Root navigation shell hosting the 4 core mobile views and quick Add FAB.
class HomeShell extends StatefulWidget {
  const HomeShell({
    super.key,
    required this.ledgerService,
    required this.syncService,
  });

  final LedgerService ledgerService;
  final SyncExportService syncService;

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int _selectedIndex = 0;

  static const _titles = [
    'Expense Tracker',
    'Transactions Ledger',
    'Cash Wallet',
    'Sync & Settings',
  ];

  Future<void> _openAddTransaction() async {
    final defaultSource = _selectedIndex == 2
        ? AppConstants.sourceCash
        : AppConstants.sourceAccount;
    await TransactionFormSheet.show(
      context,
      ledgerService: widget.ledgerService,
      initialSource: defaultSource,
    );
  }

  @override
  Widget build(BuildContext context) {
    final screens = [
      DashboardScreen(
        ledgerService: widget.ledgerService,
        onViewAllTransactions: () => setState(() => _selectedIndex = 1),
        onOpenCashWallet: () => setState(() => _selectedIndex = 2),
      ),
      TransactionsScreen(ledgerService: widget.ledgerService),
      CashWalletScreen(ledgerService: widget.ledgerService),
      SyncSettingsScreen(
        ledgerService: widget.ledgerService,
        syncService: widget.syncService,
      ),
    ];

    return Scaffold(
      appBar: AppBar(
        leading: Padding(
          padding: const EdgeInsets.all(10),
          child: ClipRRect(
            borderRadius: BorderRadius.circular(8),
            child: Image.asset(
              'assets/icon.png',
              errorBuilder: (_, _, _) => const Icon(Icons.account_balance_wallet),
            ),
          ),
        ),
        title: Text(_titles[_selectedIndex]),
        actions: [
          IconButton(
            onPressed: widget.ledgerService.toggleTheme,
            icon: Icon(
              widget.ledgerService.settings.isDarkTheme
                  ? Icons.light_mode_outlined
                  : Icons.dark_mode_outlined,
            ),
            tooltip: 'Toggle Light / Dark theme',
          ),
        ],
      ),
      body: IndexedStack(
        index: _selectedIndex,
        children: screens,
      ),
      floatingActionButton: _selectedIndex == 3
          ? null
          : FloatingActionButton.extended(
              onPressed: _openAddTransaction,
              icon: const Icon(Icons.add),
              label: Text(_selectedIndex == 2 ? 'Add Cash' : 'Add Entry'),
            ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _selectedIndex,
        onDestinationSelected: (idx) => setState(() => _selectedIndex = idx),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.dashboard_outlined),
            selectedIcon: Icon(Icons.dashboard),
            label: 'Dashboard',
          ),
          NavigationDestination(
            icon: Icon(Icons.receipt_long_outlined),
            selectedIcon: Icon(Icons.receipt_long),
            label: 'Ledger',
          ),
          NavigationDestination(
            icon: Icon(Icons.payments_outlined),
            selectedIcon: Icon(Icons.payments),
            label: 'Cash',
          ),
          NavigationDestination(
            icon: Icon(Icons.sync_outlined),
            selectedIcon: Icon(Icons.sync),
            label: 'Sync',
          ),
        ],
      ),
    );
  }
}

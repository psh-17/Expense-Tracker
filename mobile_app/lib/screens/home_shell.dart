import 'package:material_ui/material_ui.dart';

import '../config/app_constants.dart';
import '../services/ledger_service.dart';
import '../services/sync_export_service.dart';
import 'analytics_screen.dart';
import 'cash_wallet_screen.dart';
import 'dashboard_screen.dart';
import 'sync_settings_screen.dart';
import 'transaction_form_sheet.dart';
import 'transactions_screen.dart';

/// Root navigation shell with 5 tabs: Home, History, Cash, Analytics, More.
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
    'History',
    'Cash Wallet',
    'Analytics',
    'More & Backup',
  ];

  Future<void> _openQuickAdd() async {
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
    return ListenableBuilder(
      listenable: widget.ledgerService,
      builder: (context, _) {
        final screens = [
          DashboardScreen(
            key: const ValueKey('tab_home'),
            ledgerService: widget.ledgerService,
            onViewAllTransactions: () => setState(() => _selectedIndex = 1),
            onOpenCashWallet: () => setState(() => _selectedIndex = 2),
          ),
          TransactionsScreen(
            key: const ValueKey('tab_history'),
            ledgerService: widget.ledgerService,
          ),
          CashWalletScreen(
            key: const ValueKey('tab_cash'),
            ledgerService: widget.ledgerService,
          ),
          AnalyticsScreen(
            key: const ValueKey('tab_analytics'),
            ledgerService: widget.ledgerService,
          ),
          SyncSettingsScreen(
            key: const ValueKey('tab_more'),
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
                tooltip: 'Toggle theme',
              ),
            ],
          ),
          body: IndexedStack(
            index: _selectedIndex,
            children: screens,
          ),
          floatingActionButton: _selectedIndex == 1
              ? FloatingActionButton(
                  onPressed: _openQuickAdd,
                  tooltip: 'Add entry',
                  child: const Icon(Icons.add),
                )
              : null,
          bottomNavigationBar: NavigationBar(
            selectedIndex: _selectedIndex,
            onDestinationSelected: (idx) => setState(() => _selectedIndex = idx),
            destinations: const [
              NavigationDestination(
                icon: Icon(Icons.home_outlined),
                selectedIcon: Icon(Icons.home),
                label: 'Home',
              ),
              NavigationDestination(
                icon: Icon(Icons.receipt_long_outlined),
                selectedIcon: Icon(Icons.receipt_long),
                label: 'History',
              ),
              NavigationDestination(
                icon: Icon(Icons.payments_outlined),
                selectedIcon: Icon(Icons.payments),
                label: 'Cash',
              ),
              NavigationDestination(
                icon: Icon(Icons.pie_chart_outline),
                selectedIcon: Icon(Icons.pie_chart),
                label: 'Analytics',
              ),
              NavigationDestination(
                icon: Icon(Icons.tune_outlined),
                selectedIcon: Icon(Icons.tune),
                label: 'More',
              ),
            ],
          ),
        );
      },
    );
  }
}

import 'package:material_ui/material_ui.dart';

import '../config/app_constants.dart';
import '../services/ledger_service.dart';
import '../theme/app_theme.dart';
import '../utils/formatters.dart';
import '../widgets/transaction_tile.dart';
import 'transaction_form_sheet.dart';

/// Main financial dashboard displaying balances, KPI breakdown, and recent transactions.
class DashboardScreen extends StatelessWidget {
  const DashboardScreen({
    super.key,
    required this.ledgerService,
    required this.onViewAllTransactions,
    required this.onOpenCashWallet,
  });

  final LedgerService ledgerService;
  final VoidCallback onViewAllTransactions;
  final VoidCallback onOpenCashWallet;

  Future<void> _editInitialBalance(BuildContext context) async {
    final ctrl = TextEditingController(
      text: ledgerService.settings.initialBalance.toStringAsFixed(2),
    );
    final saved = await showDialog<double>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Update Account Initial Balance'),
        content: TextField(
          controller: ctrl,
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          autofocus: true,
          decoration: InputDecoration(
            labelText: 'Starting Bank Balance',
            prefixText: '${ledgerService.settings.currency} ',
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () {
              final val = double.tryParse(ctrl.text.replaceAll(',', '').trim());
              if (val != null) Navigator.pop(ctx, val);
            },
            child: const Text('Save'),
          ),
        ],
      ),
    );
    ctrl.dispose();
    if (saved != null) {
      await ledgerService.updateInitialBalance(saved);
    }
  }

  @override
  Widget build(BuildContext context) {
    final accountSummary = ledgerService.getSummary(source: AppConstants.sourceAccount);
    final cashSummary = ledgerService.getSummary(source: AppConstants.sourceCash);
    final currency = accountSummary.currency;
    final recent = ledgerService
        .getLedger(source: 'All')
        .reversed
        .take(6)
        .toList();
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final creditColor = isDark ? AppTheme.creditGreenLight : AppTheme.creditGreen;
    final debitColor = isDark ? AppTheme.debitRedLight : AppTheme.debitRed;

    return RefreshIndicator(
      onRefresh: ledgerService.refresh,
      child: ListView(
        padding: const EdgeInsets.only(bottom: 92),
        children: [
          // Hero Balance Banner
          Container(
            margin: const EdgeInsets.fromLTRB(12, 12, 12, 8),
            padding: const EdgeInsets.all(18),
            decoration: BoxDecoration(
              gradient: const LinearGradient(
                colors: [Color(0xFF0F172A), Color(0xFF1E3A8A)],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              borderRadius: BorderRadius.circular(18),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'ACCOUNT NET BALANCE',
                  style: Theme.of(context).textTheme.labelSmall?.copyWith(
                        color: const Color(0xFF93C5FD),
                        letterSpacing: 1.1,
                        fontWeight: FontWeight.w700,
                      ),
                ),
                const SizedBox(height: 6),
                Text(
                  AppFormatters.formatCurrency(
                    accountSummary.currentNetBalance,
                    symbol: currency,
                  ),
                  style: Theme.of(context).textTheme.headlineMedium?.copyWith(
                        color: accountSummary.currentNetBalance >= 0
                            ? const Color(0xFF4ADE80)
                            : const Color(0xFFF87171),
                        fontWeight: FontWeight.w800,
                      ),
                ),
                const SizedBox(height: 14),
                Row(
                  children: [
                    Expanded(
                      child: InkWell(
                        onTap: onOpenCashWallet,
                        borderRadius: BorderRadius.circular(10),
                        child: Container(
                          padding: const EdgeInsets.all(10),
                          decoration: BoxDecoration(
                            color: Colors.white.withValues(alpha: 0.08),
                            borderRadius: BorderRadius.circular(10),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Text(
                                'CASH IN HAND',
                                style: TextStyle(
                                  color: Color(0xFFFDE68A),
                                  fontSize: 10,
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                              const SizedBox(height: 2),
                              Text(
                                AppFormatters.formatCurrency(
                                  cashSummary.currentNetBalance,
                                  symbol: currency,
                                ),
                                style: const TextStyle(
                                  color: Color(0xFFFBBF24),
                                  fontSize: 15,
                                  fontWeight: FontWeight.w800,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Container(
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: Colors.white.withValues(alpha: 0.08),
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text(
                              'COMBINED TOTAL',
                              style: TextStyle(
                                color: Color(0xFFCBD5E1),
                                fontSize: 10,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                            const SizedBox(height: 2),
                            Text(
                              AppFormatters.formatCurrency(
                                ledgerService.combinedBalance,
                                symbol: currency,
                              ),
                              style: const TextStyle(
                                color: Colors.white,
                                fontSize: 15,
                                fontWeight: FontWeight.w800,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),

          // KPI Grid (Account)
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
            child: GridView.count(
              crossAxisCount: 2,
              crossAxisSpacing: 8,
              mainAxisSpacing: 8,
              childAspectRatio: 1.95,
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              children: [
                _KpiCard(
                  label: 'Initial Balance',
                  value: AppFormatters.formatCurrency(
                    accountSummary.initialBalance,
                    symbol: currency,
                  ),
                  icon: Icons.edit_outlined,
                  accent: Theme.of(context).colorScheme.primary,
                  onTap: () => _editInitialBalance(context),
                ),
                _KpiCard(
                  label: 'Total Credits',
                  value: AppFormatters.formatCurrency(
                    accountSummary.totalCredits,
                    symbol: currency,
                  ),
                  icon: Icons.trending_up_rounded,
                  accent: creditColor,
                ),
                _KpiCard(
                  label: 'Total Debits',
                  value: AppFormatters.formatCurrency(
                    accountSummary.totalDebits,
                    symbol: currency,
                  ),
                  icon: Icons.trending_down_rounded,
                  accent: debitColor,
                ),
                _KpiCard(
                  label: 'Personal / Family',
                  value:
                      '${AppFormatters.formatCurrency(accountSummary.totalPersonalExpenses, symbol: currency, decimals: 0)} / ${AppFormatters.formatCurrency(accountSummary.totalFamilyExpenses, symbol: currency, decimals: 0)}',
                  icon: Icons.groups_outlined,
                  accent: Theme.of(context).colorScheme.secondary,
                ),
              ],
            ),
          ),

          if (accountSummary.totalGrandparentsExpenses > 0)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
              child: Card(
                child: ListTile(
                  dense: true,
                  leading: const Icon(Icons.elderly_outlined),
                  title: const Text("Grandparent's Family Expenses"),
                  trailing: Text(
                    AppFormatters.formatCurrency(
                      accountSummary.totalGrandparentsExpenses,
                      symbol: currency,
                    ),
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
              ),
            ),

          // Recent Transactions Header
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 14, 12, 4),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    'Recent Transactions',
                    style: Theme.of(context).textTheme.titleMedium?.copyWith(
                          fontWeight: FontWeight.w800,
                        ),
                  ),
                ),
                TextButton(
                  onPressed: onViewAllTransactions,
                  child: const Text('View All'),
                ),
              ],
            ),
          ),

          if (recent.isEmpty)
            Padding(
              padding: const EdgeInsets.all(24),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(24),
                  child: Column(
                    children: [
                      const Icon(Icons.receipt_long_outlined, size: 42),
                      const SizedBox(height: 10),
                      Text(
                        'No transactions yet',
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      const SizedBox(height: 6),
                      const Text(
                        'Tap + Add to record a transaction, or open Sync & Backup to import your Desktop .db / CSV / JSON file.',
                        textAlign: TextAlign.center,
                      ),
                    ],
                  ),
                ),
              ),
            )
          else
            ...recent.map(
              (tx) => TransactionTile(
                transaction: tx,
                currencySymbol: currency,
                onTap: () => TransactionFormSheet.show(
                  context,
                  ledgerService: ledgerService,
                  existing: tx,
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class _KpiCard extends StatelessWidget {
  const _KpiCard({
    required this.label,
    required this.value,
    required this.icon,
    required this.accent,
    this.onTap,
  });

  final String label;
  final String value;
  final IconData icon;
  final Color accent;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      label,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: Theme.of(context).textTheme.bodySmall?.copyWith(
                            color: Theme.of(context).colorScheme.onSurfaceVariant,
                            fontWeight: FontWeight.w600,
                          ),
                    ),
                  ),
                  Icon(icon, size: 16, color: accent),
                ],
              ),
              Text(
                value,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: Theme.of(context).textTheme.titleMedium?.copyWith(
                      color: accent,
                      fontWeight: FontWeight.w800,
                    ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

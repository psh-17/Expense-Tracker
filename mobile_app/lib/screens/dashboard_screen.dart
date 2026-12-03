import 'package:material_ui/material_ui.dart';

import '../config/app_constants.dart';
import '../services/ledger_service.dart';
import '../theme/app_theme.dart';
import '../utils/formatters.dart';
import '../widgets/prompt_dialogs.dart';
import '../widgets/transaction_tile.dart';
import 'transaction_form_sheet.dart';

/// Clean, simple Home screen focused on balances, 1-tap add buttons, and recent entries.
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
    final saved = await AmountPromptDialog.show(
      context,
      title: 'Starting Bank Balance',
      initialValue: ledgerService.settings.initialBalance,
      currencySymbol: ledgerService.settings.currency,
    );
    if (saved != null) {
      await ledgerService.updateInitialBalance(saved);
    }
  }

  @override
  Widget build(BuildContext context) {
    final accountSummary = ledgerService.getSummary(source: AppConstants.sourceAccount);
    final cashSummary = ledgerService.getSummary(source: AppConstants.sourceCash);
    final currency = accountSummary.currency;
    final recent = ledgerService.getLedger(source: 'All').reversed.take(5).toList();
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final creditColor = isDark ? AppTheme.creditGreenLight : AppTheme.creditGreen;
    final debitColor = isDark ? AppTheme.debitRedLight : AppTheme.debitRed;

    return RefreshIndicator(
      onRefresh: ledgerService.refresh,
      child: ListView(
        padding: const EdgeInsets.only(bottom: 88),
        children: [
          // Main Balance Card
          Container(
            margin: const EdgeInsets.fromLTRB(12, 12, 12, 10),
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
                  'TOTAL BALANCE',
                  style: Theme.of(context).textTheme.labelSmall?.copyWith(
                        color: const Color(0xFF93C5FD),
                        letterSpacing: 1.1,
                        fontWeight: FontWeight.w700,
                      ),
                ),
                const SizedBox(height: 4),
                Text(
                  AppFormatters.formatCurrency(
                    ledgerService.combinedBalance,
                    symbol: currency,
                  ),
                  style: Theme.of(context).textTheme.headlineMedium?.copyWith(
                        color: Colors.white,
                        fontWeight: FontWeight.w800,
                      ),
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: _MiniWalletPill(
                        label: 'Bank',
                        amount: AppFormatters.formatCurrency(
                          accountSummary.currentNetBalance,
                          symbol: currency,
                        ),
                        amountColor: accountSummary.currentNetBalance >= 0
                            ? const Color(0xFF4ADE80)
                            : const Color(0xFFF87171),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: InkWell(
                        onTap: onOpenCashWallet,
                        borderRadius: BorderRadius.circular(10),
                        child: _MiniWalletPill(
                          label: 'Cash',
                          amount: AppFormatters.formatCurrency(
                            cashSummary.currentNetBalance,
                            symbol: currency,
                          ),
                          amountColor: const Color(0xFFFBBF24),
                        ),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),

          // 1-Tap Quick Actions
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12),
            child: Row(
              children: [
                Expanded(
                  child: FilledButton.icon(
                    onPressed: () => TransactionFormSheet.show(
                      context,
                      ledgerService: ledgerService,
                      initialType: AppConstants.typeDebit,
                    ),
                    style: FilledButton.styleFrom(
                      backgroundColor: AppTheme.debitRed,
                      foregroundColor: Colors.white,
                      padding: const EdgeInsets.symmetric(vertical: 13),
                    ),
                    icon: const Icon(Icons.remove_circle_outline),
                    label: const Text('Add Expense'),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: FilledButton.icon(
                    onPressed: () => TransactionFormSheet.show(
                      context,
                      ledgerService: ledgerService,
                      initialType: AppConstants.typeCredit,
                    ),
                    style: FilledButton.styleFrom(
                      backgroundColor: AppTheme.creditGreen,
                      foregroundColor: Colors.white,
                      padding: const EdgeInsets.symmetric(vertical: 13),
                    ),
                    icon: const Icon(Icons.add_circle_outline),
                    label: const Text('Add Income'),
                  ),
                ),
              ],
            ),
          ),

          // Compact Summary Strip
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 12, 12, 4),
            child: Card(
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 12),
                child: Row(
                  children: [
                    Expanded(
                      child: _StatColumn(
                        label: 'Income',
                        value: AppFormatters.formatCurrency(
                          accountSummary.totalCredits,
                          symbol: currency,
                          decimals: 0,
                        ),
                        color: creditColor,
                      ),
                    ),
                    Expanded(
                      child: _StatColumn(
                        label: 'Spent',
                        value: AppFormatters.formatCurrency(
                          accountSummary.totalDebits,
                          symbol: currency,
                          decimals: 0,
                        ),
                        color: debitColor,
                      ),
                    ),
                    Expanded(
                      child: InkWell(
                        onTap: () => _editInitialBalance(context),
                        borderRadius: BorderRadius.circular(8),
                        child: _StatColumn(
                          label: 'Starting ✎',
                          value: AppFormatters.formatCurrency(
                            accountSummary.initialBalance,
                            symbol: currency,
                            decimals: 0,
                          ),
                          color: Theme.of(context).colorScheme.primary,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),

          // Recent Transactions
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 12, 4),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    'Recent Activity',
                    style: Theme.of(context).textTheme.titleMedium?.copyWith(
                          fontWeight: FontWeight.w800,
                        ),
                  ),
                ),
                TextButton(
                  onPressed: onViewAllTransactions,
                  child: const Text('See All'),
                ),
              ],
            ),
          ),

          if (recent.isEmpty)
            Padding(
              padding: const EdgeInsets.all(16),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(22),
                  child: Column(
                    children: [
                      const Icon(Icons.receipt_long_outlined, size: 38),
                      const SizedBox(height: 8),
                      Text(
                        'No entries yet',
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      const SizedBox(height: 4),
                      const Text(
                        'Tap "Add Expense" or "Add Income" above to log your first transaction.',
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

class _MiniWalletPill extends StatelessWidget {
  const _MiniWalletPill({
    required this.label,
    required this.amount,
    required this.amountColor,
  });

  final String label;
  final String amount;
  final Color amountColor;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label.toUpperCase(),
            style: const TextStyle(
              color: Color(0xFFCBD5E1),
              fontSize: 10,
              fontWeight: FontWeight.w700,
            ),
          ),
          const SizedBox(height: 2),
          Text(
            amount,
            style: TextStyle(
              color: amountColor,
              fontSize: 14,
              fontWeight: FontWeight.w800,
            ),
          ),
        ],
      ),
    );
  }
}

class _StatColumn extends StatelessWidget {
  const _StatColumn({
    required this.label,
    required this.value,
    required this.color,
  });

  final String label;
  final String value;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Text(
          label,
          style: Theme.of(context).textTheme.bodySmall?.copyWith(
                color: Theme.of(context).colorScheme.onSurfaceVariant,
              ),
        ),
        const SizedBox(height: 2),
        Text(
          value,
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          style: Theme.of(context).textTheme.titleSmall?.copyWith(
                color: color,
                fontWeight: FontWeight.w800,
              ),
        ),
      ],
    );
  }
}

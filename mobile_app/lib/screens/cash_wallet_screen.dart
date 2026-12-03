import 'package:material_ui/material_ui.dart';

import '../config/app_constants.dart';
import '../services/ledger_service.dart';
import '../theme/app_theme.dart';
import '../utils/formatters.dart';
import '../widgets/transaction_tile.dart';
import 'transaction_form_sheet.dart';

/// Dedicated Cash Wallet screen matching the desktop CashView ledger.
class CashWalletScreen extends StatelessWidget {
  const CashWalletScreen({
    super.key,
    required this.ledgerService,
  });

  final LedgerService ledgerService;

  Future<void> _editCashInitial(BuildContext context) async {
    final ctrl = TextEditingController(
      text: ledgerService.settings.cashInitialBalance.toStringAsFixed(2),
    );
    final saved = await showDialog<double>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Update Starting Cash Balance'),
        content: TextField(
          controller: ctrl,
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          autofocus: true,
          decoration: InputDecoration(
            labelText: 'Cash Initial Balance',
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
      await ledgerService.updateCashInitialBalance(saved);
    }
  }

  @override
  Widget build(BuildContext context) {
    final summary = ledgerService.getSummary(source: AppConstants.sourceCash);
    final cashTxs = ledgerService.getLedger(source: AppConstants.sourceCash).reversed.toList();
    final currency = summary.currency;
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final creditColor = isDark ? AppTheme.creditGreenLight : AppTheme.creditGreen;
    final debitColor = isDark ? AppTheme.debitRedLight : AppTheme.debitRed;

    return RefreshIndicator(
      onRefresh: ledgerService.refresh,
      child: ListView(
        padding: const EdgeInsets.only(bottom: 92),
        children: [
          Container(
            margin: const EdgeInsets.fromLTRB(12, 12, 12, 8),
            padding: const EdgeInsets.all(18),
            decoration: BoxDecoration(
              gradient: const LinearGradient(
                colors: [Color(0xFF78350F), Color(0xFFD97706)],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              borderRadius: BorderRadius.circular(18),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Expanded(
                      child: Text(
                        'CASH IN HAND',
                        style: TextStyle(
                          color: Color(0xFFFEF3C7),
                          fontSize: 12,
                          letterSpacing: 1.1,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                    TextButton.icon(
                      onPressed: () => _editCashInitial(context),
                      icon: const Icon(Icons.edit_outlined, size: 16, color: Colors.white),
                      label: Text(
                        'Start: ${AppFormatters.formatCurrency(summary.initialBalance, symbol: currency)}',
                        style: const TextStyle(color: Colors.white, fontSize: 12),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 4),
                Text(
                  AppFormatters.formatCurrency(summary.currentNetBalance, symbol: currency),
                  style: Theme.of(context).textTheme.headlineMedium?.copyWith(
                        color: Colors.white,
                        fontWeight: FontWeight.w800,
                      ),
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: _CashStatPill(
                        label: 'Cash In',
                        value: AppFormatters.formatCurrency(summary.totalCredits, symbol: currency),
                        valueColor: const Color(0xFFBBF7D0),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: _CashStatPill(
                        label: 'Cash Out',
                        value: AppFormatters.formatCurrency(summary.totalDebits, symbol: currency),
                        valueColor: const Color(0xFFFECACA),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 10, 12, 4),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    'Cash Ledger (${cashTxs.length})',
                    style: Theme.of(context).textTheme.titleMedium?.copyWith(
                          fontWeight: FontWeight.w800,
                        ),
                  ),
                ),
                Text(
                  '+${AppFormatters.formatCurrency(summary.totalCredits, symbol: currency, decimals: 0)}  /  -${AppFormatters.formatCurrency(summary.totalDebits, symbol: currency, decimals: 0)}',
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w700,
                    color: summary.totalCredits >= summary.totalDebits ? creditColor : debitColor,
                  ),
                ),
              ],
            ),
          ),
          if (cashTxs.isEmpty)
            Padding(
              padding: const EdgeInsets.all(24),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(24),
                  child: Column(
                    children: [
                      const Icon(Icons.payments_outlined, size: 40),
                      const SizedBox(height: 8),
                      Text(
                        'No cash transactions yet',
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      const SizedBox(height: 6),
                      const Text(
                        'Tap + Add Cash below to log cash spending or cash withdrawals.',
                        textAlign: TextAlign.center,
                      ),
                    ],
                  ),
                ),
              ),
            )
          else
            ...cashTxs.map(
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

class _CashStatPill extends StatelessWidget {
  const _CashStatPill({
    required this.label,
    required this.value,
    required this.valueColor,
  });

  final String label;
  final String value;
  final Color valueColor;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
      decoration: BoxDecoration(
        color: Colors.black.withValues(alpha: 0.2),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label,
            style: const TextStyle(color: Color(0xFFFEF3C7), fontSize: 11),
          ),
          const SizedBox(height: 2),
          Text(
            value,
            style: TextStyle(color: valueColor, fontWeight: FontWeight.w800, fontSize: 14),
          ),
        ],
      ),
    );
  }
}

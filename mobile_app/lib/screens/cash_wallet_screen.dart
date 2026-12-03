import 'package:material_ui/material_ui.dart';

import '../config/app_constants.dart';
import '../services/ledger_service.dart';
import '../theme/app_theme.dart';
import '../utils/formatters.dart';
import '../widgets/prompt_dialogs.dart';
import '../widgets/transaction_tile.dart';
import 'transaction_form_sheet.dart';

/// Simple Cash Wallet screen with 1-tap cash spend/add buttons and running cash balance.
class CashWalletScreen extends StatelessWidget {
  const CashWalletScreen({
    super.key,
    required this.ledgerService,
  });

  final LedgerService ledgerService;

  Future<void> _editCashInitial(BuildContext context) async {
    final saved = await AmountPromptDialog.show(
      context,
      title: 'Starting Cash Balance',
      initialValue: ledgerService.settings.cashInitialBalance,
      currencySymbol: ledgerService.settings.currency,
    );
    if (saved != null) {
      await ledgerService.updateCashInitialBalance(saved);
    }
  }

  @override
  Widget build(BuildContext context) {
    final summary = ledgerService.getSummary(source: AppConstants.sourceCash);
    final cashTxs = ledgerService.getLedger(source: AppConstants.sourceCash).reversed.toList();
    final currency = summary.currency;

    return RefreshIndicator(
      onRefresh: ledgerService.refresh,
      child: ListView(
        padding: const EdgeInsets.only(bottom: 88),
        children: [
          Container(
            margin: const EdgeInsets.fromLTRB(12, 12, 12, 10),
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
                const SizedBox(height: 10),
                Text(
                  'In ${AppFormatters.formatCurrency(summary.totalCredits, symbol: currency)}  •  Out ${AppFormatters.formatCurrency(summary.totalDebits, symbol: currency)}',
                  style: const TextStyle(color: Color(0xFFFEF3C7), fontWeight: FontWeight.w600),
                ),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12),
            child: Row(
              children: [
                Expanded(
                  child: FilledButton.icon(
                    onPressed: () => TransactionFormSheet.show(
                      context,
                      ledgerService: ledgerService,
                      initialSource: AppConstants.sourceCash,
                      initialType: AppConstants.typeDebit,
                    ),
                    style: FilledButton.styleFrom(
                      backgroundColor: AppTheme.debitRed,
                      foregroundColor: Colors.white,
                      padding: const EdgeInsets.symmetric(vertical: 12),
                    ),
                    icon: const Icon(Icons.remove_circle_outline),
                    label: const Text('Spend Cash'),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: FilledButton.icon(
                    onPressed: () => TransactionFormSheet.show(
                      context,
                      ledgerService: ledgerService,
                      initialSource: AppConstants.sourceCash,
                      initialType: AppConstants.typeCredit,
                    ),
                    style: FilledButton.styleFrom(
                      backgroundColor: AppTheme.creditGreen,
                      foregroundColor: Colors.white,
                      padding: const EdgeInsets.symmetric(vertical: 12),
                    ),
                    icon: const Icon(Icons.add_circle_outline),
                    label: const Text('Add Cash'),
                  ),
                ),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 14, 12, 4),
            child: Text(
              'Cash History (${cashTxs.length})',
              style: Theme.of(context).textTheme.titleMedium?.copyWith(
                    fontWeight: FontWeight.w800,
                  ),
            ),
          ),
          if (cashTxs.isEmpty)
            Padding(
              padding: const EdgeInsets.all(16),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(22),
                  child: Column(
                    children: [
                      const Icon(Icons.payments_outlined, size: 38),
                      const SizedBox(height: 8),
                      Text(
                        'No cash entries yet',
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      const SizedBox(height: 4),
                      const Text(
                        'Tap "Spend Cash" or "Add Cash" above to track physical cash.',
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

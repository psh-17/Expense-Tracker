import 'package:material_ui/material_ui.dart';

import '../models/transaction_item.dart';
import '../theme/app_theme.dart';
import '../utils/formatters.dart';

/// Card row displaying a single transaction with semantic colors and running balance.
class TransactionTile extends StatelessWidget {
  const TransactionTile({
    super.key,
    required this.transaction,
    required this.currencySymbol,
    this.onTap,
  });

  final TransactionItem transaction;
  final String currencySymbol;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final isCredit = transaction.isCredit;
    final amountColor = isCredit
        ? (isDark ? AppTheme.creditGreenLight : AppTheme.creditGreen)
        : (isDark ? AppTheme.debitRedLight : AppTheme.debitRed);
    final netBal = transaction.netBalance ?? 0.0;
    final netColor = netBal >= 0
        ? (isDark ? AppTheme.creditGreenLight : AppTheme.creditGreen)
        : (isDark ? AppTheme.debitRedLight : AppTheme.debitRed);
    final sourceColor = transaction.isCash
        ? (isDark ? AppTheme.cashAmberLight : AppTheme.cashAmber)
        : (isDark ? const Color(0xFF60A5FA) : AppTheme.accentBlue);

    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 5),
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  CircleAvatar(
                    radius: 18,
                    backgroundColor: amountColor.withValues(alpha: 0.14),
                    child: Icon(
                      isCredit ? Icons.arrow_downward_rounded : Icons.arrow_upward_rounded,
                      color: amountColor,
                      size: 19,
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          transaction.purpose,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: Theme.of(context).textTheme.titleSmall?.copyWith(
                                fontWeight: FontWeight.w700,
                              ),
                        ),
                        const SizedBox(height: 3),
                        Text(
                          '${transaction.sNo != null ? "#${transaction.sNo} • " : ""}${AppFormatters.formatDisplayDate(transaction.transactionDate)}',
                          style: Theme.of(context).textTheme.bodySmall?.copyWith(
                                color: Theme.of(context).colorScheme.onSurfaceVariant,
                              ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      Text(
                        '${isCredit ? "+" : "-"}${AppFormatters.formatCurrency(transaction.amount, symbol: currencySymbol)}',
                        style: Theme.of(context).textTheme.titleSmall?.copyWith(
                              color: amountColor,
                              fontWeight: FontWeight.w800,
                            ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        'Bal ${AppFormatters.formatCurrency(netBal, symbol: currencySymbol)}',
                        style: Theme.of(context).textTheme.bodySmall?.copyWith(
                              color: netColor,
                              fontWeight: FontWeight.w600,
                            ),
                      ),
                    ],
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Wrap(
                spacing: 6,
                runSpacing: 4,
                children: [
                  _TagChip(
                    label: transaction.source,
                    color: sourceColor,
                  ),
                  _TagChip(
                    label: transaction.paymentType,
                    color: Theme.of(context).colorScheme.secondary,
                  ),
                  _TagChip(
                    label: transaction.category,
                    color: Theme.of(context).colorScheme.outline,
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _TagChip extends StatelessWidget {
  const _TagChip({required this.label, required this.color});

  final String label;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(999),
      ),
      child: Text(
        label,
        style: TextStyle(
          fontSize: 11,
          fontWeight: FontWeight.w600,
          color: color,
        ),
      ),
    );
  }
}

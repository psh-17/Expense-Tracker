import 'package:material_ui/material_ui.dart';

import '../config/app_constants.dart';
import '../services/ledger_service.dart';
import '../theme/app_theme.dart';
import '../utils/formatters.dart';
import '../widgets/transaction_tile.dart';
import 'transaction_form_sheet.dart';

/// Full searchable and filterable transaction ledger screen.
class TransactionsScreen extends StatefulWidget {
  const TransactionsScreen({
    super.key,
    required this.ledgerService,
  });

  final LedgerService ledgerService;

  @override
  State<TransactionsScreen> createState() => _TransactionsScreenState();
}

class _TransactionsScreenState extends State<TransactionsScreen> {
  final _searchCtrl = TextEditingController();
  String _source = 'All';
  String _txType = 'All';
  String _paymentType = 'All';
  String _category = 'All';
  bool _newestFirst = true;

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  void _resetFilters() {
    setState(() {
      _searchCtrl.clear();
      _source = 'All';
      _txType = 'All';
      _paymentType = 'All';
      _category = 'All';
      _newestFirst = true;
    });
  }

  @override
  Widget build(BuildContext context) {
    final currency = widget.ledgerService.settings.currency;
    final items = widget.ledgerService.filterTransactions(
      source: _source,
      searchQuery: _searchCtrl.text,
      transactionType: _txType,
      paymentType: _paymentType,
      category: _category,
      newestFirst: _newestFirst,
    );

    var filteredCredits = 0.0;
    var filteredDebits = 0.0;
    for (final tx in items) {
      if (tx.isCredit) {
        filteredCredits += tx.amount;
      } else {
        filteredDebits += tx.amount;
      }
    }

    final isDark = Theme.of(context).brightness == Brightness.dark;
    final creditColor = isDark ? AppTheme.creditGreenLight : AppTheme.creditGreen;
    final debitColor = isDark ? AppTheme.debitRedLight : AppTheme.debitRed;
    final categories = ['All', ...widget.ledgerService.categories];

    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(12, 12, 12, 6),
          child: TextField(
            controller: _searchCtrl,
            onChanged: (_) => setState(() {}),
            decoration: InputDecoration(
              hintText: 'Search purpose, category, or amount...',
              prefixIcon: const Icon(Icons.search),
              suffixIcon: _searchCtrl.text.isNotEmpty
                  ? IconButton(
                      onPressed: () => setState(() => _searchCtrl.clear()),
                      icon: const Icon(Icons.clear),
                    )
                  : null,
            ),
          ),
        ),
        SizedBox(
          height: 44,
          child: ListView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 12),
            children: [
              for (final src in ['All', AppConstants.sourceAccount, AppConstants.sourceCash])
                Padding(
                  padding: const EdgeInsets.only(right: 6),
                  child: ChoiceChip(
                    label: Text(src == 'All' ? 'All Sources' : src),
                    selected: _source == src,
                    onSelected: (_) => setState(() => _source = src),
                  ),
                ),
              for (final tp in ['All', AppConstants.typeCredit, AppConstants.typeDebit])
                Padding(
                  padding: const EdgeInsets.only(right: 6),
                  child: ChoiceChip(
                    label: Text(tp == 'All' ? 'All Types' : tp),
                    selected: _txType == tp,
                    onSelected: (_) => setState(() => _txType = tp),
                  ),
                ),
              Padding(
                padding: const EdgeInsets.only(right: 6),
                child: ActionChip(
                  avatar: Icon(
                    _newestFirst ? Icons.arrow_downward : Icons.arrow_upward,
                    size: 16,
                  ),
                  label: Text(_newestFirst ? 'Newest' : 'Oldest'),
                  onPressed: () => setState(() => _newestFirst = !_newestFirst),
                ),
              ),
              if (_source != 'All' ||
                  _txType != 'All' ||
                  _paymentType != 'All' ||
                  _category != 'All' ||
                  _searchCtrl.text.isNotEmpty)
                ActionChip(
                  label: const Text('Reset'),
                  onPressed: _resetFilters,
                ),
            ],
          ),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(12, 4, 12, 6),
          child: Row(
            children: [
              Expanded(
                child: DropdownButtonFormField<String>(
                  initialValue: _paymentType,
                  isDense: true,
                  decoration: const InputDecoration(
                    labelText: 'Payment',
                    contentPadding: EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                  ),
                  items: ['All', ...AppConstants.paymentTypes]
                      .map((p) => DropdownMenuItem(value: p, child: Text(p, overflow: TextOverflow.ellipsis)))
                      .toList(),
                  onChanged: (v) {
                    if (v != null) setState(() => _paymentType = v);
                  },
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: DropdownButtonFormField<String>(
                  initialValue: categories.contains(_category) ? _category : 'All',
                  isDense: true,
                  decoration: const InputDecoration(
                    labelText: 'Category',
                    contentPadding: EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                  ),
                  items: categories
                      .map((c) => DropdownMenuItem(value: c, child: Text(c, overflow: TextOverflow.ellipsis)))
                      .toList(),
                  onChanged: (v) {
                    if (v != null) setState(() => _category = v);
                  },
                ),
              ),
            ],
          ),
        ),
        Container(
          margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 2),
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
          decoration: BoxDecoration(
            color: Theme.of(context).colorScheme.surfaceContainerHighest.withValues(alpha: 0.45),
            borderRadius: BorderRadius.circular(10),
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                '${items.length} entries',
                style: Theme.of(context).textTheme.bodySmall?.copyWith(fontWeight: FontWeight.w700),
              ),
              Text(
                '+${AppFormatters.formatCurrency(filteredCredits, symbol: currency, decimals: 0)}',
                style: TextStyle(color: creditColor, fontWeight: FontWeight.w700, fontSize: 12),
              ),
              Text(
                '-${AppFormatters.formatCurrency(filteredDebits, symbol: currency, decimals: 0)}',
                style: TextStyle(color: debitColor, fontWeight: FontWeight.w700, fontSize: 12),
              ),
            ],
          ),
        ),
        Expanded(
          child: items.isEmpty
              ? Center(
                  child: Text(
                    'No matching transactions.',
                    style: Theme.of(context).textTheme.bodyMedium,
                  ),
                )
              : ListView.builder(
                  padding: const EdgeInsets.only(bottom: 92, top: 4),
                  itemCount: items.length,
                  itemBuilder: (_, idx) {
                    final tx = items[idx];
                    return TransactionTile(
                      transaction: tx,
                      currencySymbol: currency,
                      onTap: () => TransactionFormSheet.show(
                        context,
                        ledgerService: widget.ledgerService,
                        existing: tx,
                      ),
                    );
                  },
                ),
        ),
      ],
    );
  }
}

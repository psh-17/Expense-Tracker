import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../config/app_constants.dart';
import '../services/ledger_service.dart';
import '../theme/app_theme.dart';
import '../utils/formatters.dart';
import '../widgets/transaction_tile.dart';
import 'transaction_form_sheet.dart';

/// Simple, uncluttered History screen with quick filters, Monthly view, and Date filtering.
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
  String _quickFilter = 'All'; // All, Bank, Cash, Expense, Income
  String _paymentType = 'All';
  String _category = 'All';
  bool _newestFirst = true;

  bool _monthlyMode = false;
  String? _selectedMonthKey;
  DateTime? _fromDate;
  DateTime? _toDate;

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  bool get _hasAdvancedFilters =>
      _paymentType != 'All' || _category != 'All' || !_newestFirst;

  bool get _hasDateFilter => _fromDate != null || _toDate != null;

  String _formatMonthLabel(String monthKey) {
    try {
      return DateFormat('MMM yyyy').format(DateTime.parse('$monthKey-01'));
    } catch (_) {
      return monthKey;
    }
  }

  String _dateChipLabel() {
    if (_fromDate == null && _toDate == null) return 'Filter by Date';
    final fromStr = AppFormatters.formatDisplayDate(AppFormatters.toIsoDate(_fromDate!));
    if (_toDate == null ||
        AppFormatters.toIsoDate(_fromDate!) == AppFormatters.toIsoDate(_toDate!)) {
      return fromStr;
    }
    final toStr = AppFormatters.formatDisplayDate(AppFormatters.toIsoDate(_toDate!));
    return '$fromStr – $toStr';
  }

  Future<void> _openDateFilterOptions() async {
    await showModalBottomSheet<void>(
      context: context,
      builder: (ctx) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              leading: const Icon(Icons.today_outlined),
              title: const Text('Today'),
              onTap: () {
                final now = DateTime.now();
                final today = DateTime(now.year, now.month, now.day);
                setState(() {
                  _monthlyMode = false;
                  _fromDate = today;
                  _toDate = today;
                });
                Navigator.pop(ctx);
              },
            ),
            ListTile(
              leading: const Icon(Icons.calendar_today_outlined),
              title: const Text('Pick a Single Date'),
              onTap: () async {
                Navigator.pop(ctx);
                final picked = await showDatePicker(
                  context: context,
                  initialDate: _fromDate ?? DateTime.now(),
                  firstDate: DateTime(2000),
                  lastDate: DateTime(2100),
                );
                if (picked != null && mounted) {
                  setState(() {
                    _monthlyMode = false;
                    _fromDate = picked;
                    _toDate = picked;
                  });
                }
              },
            ),
            ListTile(
              leading: const Icon(Icons.date_range_outlined),
              title: const Text('Pick a Date Range'),
              onTap: () async {
                Navigator.pop(ctx);
                final picked = await showDateRangePicker(
                  context: context,
                  firstDate: DateTime(2000),
                  lastDate: DateTime(2100),
                  initialDateRange: _fromDate != null && _toDate != null
                      ? DateTimeRange(start: _fromDate!, end: _toDate!)
                      : null,
                );
                if (picked != null && mounted) {
                  setState(() {
                    _monthlyMode = false;
                    _fromDate = picked.start;
                    _toDate = picked.end;
                  });
                }
              },
            ),
            if (_hasDateFilter)
              ListTile(
                leading: const Icon(Icons.clear),
                title: const Text('Clear Date Filter'),
                onTap: () {
                  setState(() {
                    _fromDate = null;
                    _toDate = null;
                  });
                  Navigator.pop(ctx);
                },
              ),
          ],
        ),
      ),
    );
  }

  Future<void> _openFilterSheet() async {
    var tempPayment = _paymentType;
    var tempCategory = _category;
    var tempNewest = _newestFirst;
    final categories = ['All', ...widget.ledgerService.categories];

    await showModalBottomSheet<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheetState) {
          return Padding(
            padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        'Filter & Sort',
                        style: Theme.of(ctx).textTheme.titleMedium?.copyWith(
                              fontWeight: FontWeight.w800,
                            ),
                      ),
                    ),
                    TextButton(
                      onPressed: () {
                        setSheetState(() {
                          tempPayment = 'All';
                          tempCategory = 'All';
                          tempNewest = true;
                        });
                      },
                      child: const Text('Reset'),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                DropdownButtonFormField<String>(
                  initialValue: tempPayment,
                  decoration: const InputDecoration(labelText: 'For Who'),
                  items: ['All', ...AppConstants.paymentTypes]
                      .map((p) => DropdownMenuItem(value: p, child: Text(p)))
                      .toList(),
                  onChanged: (v) {
                    if (v != null) setSheetState(() => tempPayment = v);
                  },
                ),
                const SizedBox(height: 10),
                DropdownButtonFormField<String>(
                  initialValue: categories.contains(tempCategory) ? tempCategory : 'All',
                  decoration: const InputDecoration(labelText: 'Category'),
                  items: categories
                      .map((c) => DropdownMenuItem(value: c, child: Text(c)))
                      .toList(),
                  onChanged: (v) {
                    if (v != null) setSheetState(() => tempCategory = v);
                  },
                ),
                const SizedBox(height: 10),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Newest First'),
                  value: tempNewest,
                  onChanged: (v) => setSheetState(() => tempNewest = v),
                ),
                const SizedBox(height: 12),
                FilledButton(
                  onPressed: () {
                    setState(() {
                      _paymentType = tempPayment;
                      _category = tempCategory;
                      _newestFirst = tempNewest;
                    });
                    Navigator.pop(ctx);
                  },
                  child: const Text('Apply'),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final currency = widget.ledgerService.settings.currency;
    final sourceFilter = switch (_quickFilter) {
      'Bank' => AppConstants.sourceAccount,
      'Cash' => AppConstants.sourceCash,
      _ => 'All',
    };
    final typeFilter = switch (_quickFilter) {
      'Income' => AppConstants.typeCredit,
      'Expense' => AppConstants.typeDebit,
      _ => 'All',
    };

    final availableMonths = widget.ledgerService.getAvailableMonths(source: sourceFilter);
    final activeMonthKey = _monthlyMode
        ? (availableMonths.contains(_selectedMonthKey) ? _selectedMonthKey : availableMonths.first)
        : null;

    final items = widget.ledgerService.filterTransactions(
      source: sourceFilter,
      searchQuery: _searchCtrl.text,
      transactionType: typeFilter,
      paymentType: _paymentType,
      category: _category,
      monthKey: activeMonthKey,
      fromDate: _fromDate != null ? AppFormatters.toIsoDate(_fromDate!) : null,
      toDate: _toDate != null ? AppFormatters.toIsoDate(_toDate!) : null,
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

    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(12, 12, 12, 6),
          child: Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _searchCtrl,
                  onChanged: (_) => setState(() {}),
                  decoration: InputDecoration(
                    hintText: 'Search entries...',
                    prefixIcon: const Icon(Icons.search),
                    isDense: true,
                    suffixIcon: _searchCtrl.text.isNotEmpty
                        ? IconButton(
                            onPressed: () => setState(() => _searchCtrl.clear()),
                            icon: const Icon(Icons.clear),
                          )
                        : null,
                  ),
                ),
              ),
              const SizedBox(width: 8),
              IconButton.filledTonal(
                onPressed: _openFilterSheet,
                icon: Badge(
                  isLabelVisible: _hasAdvancedFilters,
                  child: const Icon(Icons.tune_rounded),
                ),
                tooltip: 'More filters & sort',
              ),
            ],
          ),
        ),
        SizedBox(
          height: 42,
          child: ListView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 12),
            children: [
              for (final f in ['All', 'Bank', 'Cash', 'Expense', 'Income'])
                Padding(
                  padding: const EdgeInsets.only(right: 6),
                  child: ChoiceChip(
                    label: Text(f),
                    selected: _quickFilter == f,
                    onSelected: (_) => setState(() => _quickFilter = f),
                  ),
                ),
            ],
          ),
        ),
        // Monthly + Filter by Date Bar
        Padding(
          padding: const EdgeInsets.fromLTRB(12, 4, 12, 4),
          child: SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(
              children: [
                ChoiceChip(
                  avatar: const Icon(Icons.calendar_view_month_outlined, size: 16),
                  label: const Text('Monthly'),
                  selected: _monthlyMode,
                  onSelected: (selected) {
                    setState(() {
                      _monthlyMode = selected;
                      if (selected) {
                        _selectedMonthKey ??= availableMonths.first;
                        _fromDate = null;
                        _toDate = null;
                      }
                    });
                  },
                ),
                if (_monthlyMode) ...[
                  const SizedBox(width: 6),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10),
                    decoration: BoxDecoration(
                      color: Theme.of(context).colorScheme.surfaceContainerHighest.withValues(alpha: 0.5),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: DropdownButtonHideUnderline(
                      child: DropdownButton<String>(
                        value: activeMonthKey,
                        isDense: true,
                        items: availableMonths
                            .map(
                              (m) => DropdownMenuItem(
                                value: m,
                                child: Text(
                                  _formatMonthLabel(m),
                                  style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                                ),
                              ),
                            )
                            .toList(),
                        onChanged: (val) {
                          if (val != null) setState(() => _selectedMonthKey = val);
                        },
                      ),
                    ),
                  ),
                ],
                const SizedBox(width: 6),
                InputChip(
                  avatar: const Icon(Icons.event_outlined, size: 16),
                  label: Text(_dateChipLabel()),
                  selected: _hasDateFilter,
                  onPressed: _openDateFilterOptions,
                  onDeleted: _hasDateFilter
                      ? () => setState(() {
                            _fromDate = null;
                            _toDate = null;
                          })
                      : null,
                ),
              ],
            ),
          ),
        ),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                '${items.length} entries',
                style: Theme.of(context).textTheme.bodySmall?.copyWith(fontWeight: FontWeight.w700),
              ),
              Text(
                'In ${AppFormatters.formatCurrency(filteredCredits, symbol: currency, decimals: 0)}  •  Out ${AppFormatters.formatCurrency(filteredDebits, symbol: currency, decimals: 0)}',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                  color: filteredCredits >= filteredDebits ? creditColor : debitColor,
                ),
              ),
            ],
          ),
        ),
        Expanded(
          child: items.isEmpty
              ? Center(
                  child: Text(
                    'No matching entries.',
                    style: Theme.of(context).textTheme.bodyMedium,
                  ),
                )
              : ListView.builder(
                  padding: const EdgeInsets.only(bottom: 88),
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

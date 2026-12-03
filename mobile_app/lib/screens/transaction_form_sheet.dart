import 'package:material_ui/material_ui.dart';

import '../config/app_constants.dart';
import '../models/transaction_item.dart';
import '../services/ledger_service.dart';
import '../theme/app_theme.dart';
import '../utils/formatters.dart';
import '../widgets/prompt_dialogs.dart';

/// Streamlined modal sheet for logging or editing an expense/income entry in seconds.
class TransactionFormSheet extends StatefulWidget {
  const TransactionFormSheet({
    super.key,
    required this.ledgerService,
    this.existing,
    this.initialSource,
    this.initialType,
  });

  final LedgerService ledgerService;
  final TransactionItem? existing;
  final String? initialSource;
  final String? initialType;

  static Future<bool?> show(
    BuildContext context, {
    required LedgerService ledgerService,
    TransactionItem? existing,
    String? initialSource,
    String? initialType,
  }) {
    return showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (_) => TransactionFormSheet(
        ledgerService: ledgerService,
        existing: existing,
        initialSource: initialSource,
        initialType: initialType,
      ),
    );
  }

  @override
  State<TransactionFormSheet> createState() => _TransactionFormSheetState();
}

class _TransactionFormSheetState extends State<TransactionFormSheet> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _amountCtrl;
  late final TextEditingController _purposeCtrl;
  late final TextEditingController _prevBalCtrl;

  late String _txType;
  late String _source;
  late String _paymentType;
  late String _category;
  late DateTime _selectedDate;
  bool _categoryTouched = false;
  bool _showMoreOptions = false;
  bool _saving = false;

  bool get _isEditing => widget.existing != null;

  bool get _needsFirstInitialBalance =>
      !_isEditing && widget.ledgerService.getLedger(source: _source).isEmpty;

  @override
  void initState() {
    super.initState();
    final ex = widget.existing;
    _txType = ex?.transactionType ?? widget.initialType ?? AppConstants.typeDebit;
    _source = ex?.source ?? widget.initialSource ?? AppConstants.sourceAccount;
    _paymentType = ex?.paymentType ?? AppConstants.paymentPersonal;
    final available = widget.ledgerService.categories;
    _category = ex?.category ??
        (available.isNotEmpty ? available.first : AppConstants.fallbackDeletedCategory);
    _selectedDate = ex != null
        ? (DateTime.tryParse(ex.transactionDate) ?? DateTime.now())
        : DateTime.now();

    _amountCtrl = TextEditingController(
      text: ex != null ? ex.amount.toStringAsFixed(2) : '',
    );
    _purposeCtrl = TextEditingController(text: ex?.purpose ?? '');
    final defaultStart = _source == AppConstants.sourceCash
        ? widget.ledgerService.settings.cashInitialBalance
        : widget.ledgerService.settings.initialBalance;
    _prevBalCtrl = TextEditingController(text: defaultStart.toStringAsFixed(2));
    _categoryTouched = _isEditing;
    _showMoreOptions = _isEditing;
  }

  @override
  void dispose() {
    _amountCtrl.dispose();
    _purposeCtrl.dispose();
    _prevBalCtrl.dispose();
    super.dispose();
  }

  void _onPurposeChanged(String value) {
    if (_categoryTouched) return;
    final inferred = widget.ledgerService.suggestCategorization(value);
    if (inferred == null) return;
    if (inferred.category == _category && inferred.paymentType == _paymentType) {
      return;
    }
    setState(() {
      _paymentType = inferred.paymentType;
      _category = inferred.category;
    });
  }

  void _addQuickAmount(double delta) {
    final current = double.tryParse(_amountCtrl.text.replaceAll(',', '').trim()) ?? 0.0;
    final updated = current + delta;
    _amountCtrl.text = updated.toStringAsFixed(updated % 1 == 0 ? 0 : 2);
  }

  Future<void> _pickDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _selectedDate,
      firstDate: DateTime(2000),
      lastDate: DateTime(2100),
    );
    if (picked != null) {
      setState(() => _selectedDate = picked);
    }
  }

  Future<void> _addNewCategoryDialog() async {
    final raw = await TextPromptDialog.show(
      context,
      title: 'New Category',
      label: 'Category name',
      hint: 'e.g., Travel, Fitness',
    );
    if (raw == null || !mounted) return;
    try {
      final created = await widget.ledgerService.addCategory(raw);
      if (mounted) {
        setState(() {
          _category = created;
          _categoryTouched = true;
        });
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(e.toString())),
        );
      }
    }
  }

  Future<void> _save() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;

    final amount = double.parse(_amountCtrl.text.replaceAll(',', '').trim());
    final prevBal = _needsFirstInitialBalance
        ? double.tryParse(_prevBalCtrl.text.replaceAll(',', '').trim())
        : null;

    setState(() => _saving = true);
    try {
      final item = TransactionItem(
        transactionId: widget.existing?.transactionId,
        transactionDate: AppFormatters.toIsoDate(_selectedDate),
        amount: amount,
        transactionType: _txType,
        purpose: _purposeCtrl.text.trim(),
        paymentType: _paymentType,
        category: _category,
        source: _source,
        createdAt: widget.existing?.createdAt,
        previousBalance: prevBal,
      );
      if (_isEditing) {
        await widget.ledgerService.updateTransaction(item);
      } else {
        await widget.ledgerService.addTransaction(item);
      }
      if (mounted) Navigator.pop(context, true);
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not save: $e')),
        );
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Future<void> _confirmDelete() async {
    final txId = widget.existing?.transactionId;
    if (txId == null) return;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Delete Entry'),
        content: Text(
          'Delete "${widget.existing!.purpose}" (${AppFormatters.formatCurrency(widget.existing!.amount)})?',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: AppTheme.debitRed),
            onPressed: () => Navigator.pop(ctx, true),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    if (confirmed == true) {
      await widget.ledgerService.deleteTransaction(txId);
      if (mounted) Navigator.pop(context, true);
    }
  }

  String _dateButtonLabel() {
    final now = DateTime.now();
    if (_selectedDate.year == now.year &&
        _selectedDate.month == now.month &&
        _selectedDate.day == now.day) {
      return 'Today';
    }
    return AppFormatters.formatDisplayDate(AppFormatters.toIsoDate(_selectedDate));
  }

  @override
  Widget build(BuildContext context) {
    final categories = widget.ledgerService.categories.toSet().toList();
    if (categories.isEmpty) {
      categories.add(AppConstants.fallbackDeletedCategory);
    }
    if (!categories.contains(_category)) {
      if (!_isEditing) {
        _category = categories.first;
      } else {
        categories.add(_category);
      }
    }
    final currency = widget.ledgerService.settings.currency;
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;
    final isExpense = _txType == AppConstants.typeDebit;

    return Padding(
      padding: EdgeInsets.fromLTRB(16, 14, 16, bottomInset + 18),
      child: SingleChildScrollView(
        child: Form(
          key: _formKey,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      _isEditing
                          ? 'Edit Entry'
                          : (isExpense ? 'New Expense' : 'New Income'),
                      style: Theme.of(context).textTheme.titleLarge?.copyWith(
                            fontWeight: FontWeight.w800,
                          ),
                    ),
                  ),
                  if (_isEditing)
                    IconButton(
                      onPressed: _saving ? null : _confirmDelete,
                      icon: const Icon(Icons.delete_outline, color: AppTheme.debitRed),
                      tooltip: 'Delete entry',
                    ),
                  IconButton(
                    onPressed: () => Navigator.pop(context),
                    icon: const Icon(Icons.close),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Row(
                children: [
                  Expanded(
                    child: SegmentedButton<String>(
                      showSelectedIcon: false,
                      segments: const [
                        ButtonSegment(value: AppConstants.typeDebit, label: Text('Expense')),
                        ButtonSegment(value: AppConstants.typeCredit, label: Text('Income')),
                      ],
                      selected: {_txType},
                      onSelectionChanged: (val) => setState(() => _txType = val.first),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: SegmentedButton<String>(
                      showSelectedIcon: false,
                      segments: const [
                        ButtonSegment(value: AppConstants.sourceAccount, label: Text('Bank')),
                        ButtonSegment(value: AppConstants.sourceCash, label: Text('Cash')),
                      ],
                      selected: {_source},
                      onSelectionChanged: (val) {
                        setState(() {
                          _source = val.first;
                          final start = _source == AppConstants.sourceCash
                              ? widget.ledgerService.settings.cashInitialBalance
                              : widget.ledgerService.settings.initialBalance;
                          _prevBalCtrl.text = start.toStringAsFixed(2);
                        });
                      },
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              TextFormField(
                controller: _amountCtrl,
                autofocus: !_isEditing,
                keyboardType: const TextInputType.numberWithOptions(decimal: true),
                style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                      fontWeight: FontWeight.w800,
                    ),
                decoration: InputDecoration(
                  labelText: 'Amount',
                  prefixText: '$currency ',
                  hintText: '0',
                ),
                validator: (val) {
                  final parsed = double.tryParse((val ?? '').replaceAll(',', '').trim());
                  if (parsed == null || parsed <= 0) {
                    return 'Enter an amount greater than 0.';
                  }
                  return null;
                },
              ),
              if (!_isEditing) ...[
                const SizedBox(height: 8),
                Wrap(
                  spacing: 6,
                  children: [50.0, 100.0, 500.0, 1000.0]
                      .map(
                        (amt) => ActionChip(
                          label: Text('+$currency${amt.toInt()}'),
                          onPressed: () => _addQuickAmount(amt),
                        ),
                      )
                      .toList(),
                ),
              ],
              const SizedBox(height: 12),
              TextFormField(
                controller: _purposeCtrl,
                textCapitalization: TextCapitalization.sentences,
                decoration: const InputDecoration(
                  labelText: 'What is this for?',
                  hintText: 'e.g., Groceries, Coffee, Electricity bill',
                ),
                onChanged: _onPurposeChanged,
                validator: (val) {
                  if (val == null || val.trim().isEmpty) {
                    return 'Please enter a short description.';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  ActionChip(
                    avatar: const Icon(Icons.calendar_today_outlined, size: 16),
                    label: Text(_dateButtonLabel()),
                    onPressed: _pickDate,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: DropdownButtonFormField<String>(
                      key: ValueKey(_category),
                      initialValue: _category,
                      isDense: true,
                      decoration: const InputDecoration(
                        labelText: 'Category',
                        contentPadding: EdgeInsets.symmetric(horizontal: 10, vertical: 10),
                      ),
                      items: categories
                          .map((c) => DropdownMenuItem(value: c, child: Text(c)))
                          .toList(),
                      onChanged: (val) {
                        if (val != null) {
                          setState(() {
                            _category = val;
                            _categoryTouched = true;
                          });
                        }
                      },
                    ),
                  ),
                  const SizedBox(width: 6),
                  IconButton.filledTonal(
                    onPressed: _addNewCategoryDialog,
                    icon: const Icon(Icons.add),
                    tooltip: 'Add category',
                  ),
                ],
              ),
              const SizedBox(height: 8),
              InkWell(
                onTap: () => setState(() => _showMoreOptions = !_showMoreOptions),
                borderRadius: BorderRadius.circular(8),
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 6, horizontal: 4),
                  child: Row(
                    children: [
                      Icon(
                        _showMoreOptions ? Icons.expand_less : Icons.expand_more,
                        size: 18,
                      ),
                      const SizedBox(width: 6),
                      Text(
                        'For: $_paymentType',
                        style: Theme.of(context).textTheme.bodySmall?.copyWith(
                              fontWeight: FontWeight.w600,
                            ),
                      ),
                      const Spacer(),
                      Text(
                        _showMoreOptions ? 'Hide' : 'Change',
                        style: TextStyle(
                          fontSize: 12,
                          color: Theme.of(context).colorScheme.primary,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              if (_showMoreOptions) ...[
                Wrap(
                  spacing: 8,
                  runSpacing: 6,
                  children: AppConstants.paymentTypes
                      .map(
                        (pt) => ChoiceChip(
                          label: Text(pt),
                          selected: _paymentType == pt,
                          onSelected: (_) => setState(() => _paymentType = pt),
                        ),
                      )
                      .toList(),
                ),
                if (_needsFirstInitialBalance) ...[
                  const SizedBox(height: 10),
                  TextFormField(
                    controller: _prevBalCtrl,
                    keyboardType: const TextInputType.numberWithOptions(decimal: true),
                    decoration: InputDecoration(
                      labelText: 'Starting $_source Balance',
                      prefixText: '$currency ',
                    ),
                  ),
                ],
              ],
              const SizedBox(height: 16),
              FilledButton.icon(
                onPressed: _saving ? null : _save,
                icon: Icon(_isEditing ? Icons.save_outlined : Icons.check_circle_outline),
                label: Text(_saving
                    ? 'Saving...'
                    : (_isEditing ? 'Save Changes' : 'Save')),
                style: FilledButton.styleFrom(
                  padding: const EdgeInsets.symmetric(vertical: 14),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

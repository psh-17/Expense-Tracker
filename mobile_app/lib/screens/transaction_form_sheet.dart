import 'package:material_ui/material_ui.dart';

import '../config/app_constants.dart';
import '../models/transaction_item.dart';
import '../services/ledger_service.dart';
import '../theme/app_theme.dart';
import '../utils/formatters.dart';

/// Modal bottom sheet for adding or editing a transaction.
class TransactionFormSheet extends StatefulWidget {
  const TransactionFormSheet({
    super.key,
    required this.ledgerService,
    this.existing,
    this.initialSource,
  });

  final LedgerService ledgerService;
  final TransactionItem? existing;
  final String? initialSource;

  static Future<bool?> show(
    BuildContext context, {
    required LedgerService ledgerService,
    TransactionItem? existing,
    String? initialSource,
  }) {
    return showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      builder: (_) => TransactionFormSheet(
        ledgerService: ledgerService,
        existing: existing,
        initialSource: initialSource,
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
  bool _saving = false;

  bool get _isEditing => widget.existing != null;

  bool get _needsFirstInitialBalance =>
      !_isEditing && widget.ledgerService.getLedger(source: _source).isEmpty;

  @override
  void initState() {
    super.initState();
    final ex = widget.existing;
    _txType = ex?.transactionType ?? AppConstants.typeDebit;
    _source = ex?.source ?? widget.initialSource ?? AppConstants.sourceAccount;
    _paymentType = ex?.paymentType ?? AppConstants.paymentPersonal;
    _category = ex?.category ?? AppConstants.defaultCategory;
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
    final inferred = AppConstants.inferFromPurpose(value);
    if (inferred != null) {
      setState(() {
        _paymentType = inferred.paymentType;
        if (widget.ledgerService.categories.contains(inferred.category)) {
          _category = inferred.category;
        }
      });
    }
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
    final ctrl = TextEditingController();
    final created = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('New Category'),
        content: TextField(
          controller: ctrl,
          autofocus: true,
          textCapitalization: TextCapitalization.words,
          decoration: const InputDecoration(
            labelText: 'Category name',
            hintText: 'e.g., Travel, Fitness',
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () async {
              final raw = ctrl.text.trim();
              if (raw.isEmpty) return;
              try {
                final added = await widget.ledgerService.addCategory(raw);
                if (ctx.mounted) Navigator.pop(ctx, added);
              } catch (e) {
                if (ctx.mounted) {
                  ScaffoldMessenger.of(ctx).showSnackBar(
                    SnackBar(content: Text(e.toString())),
                  );
                }
              }
            },
            child: const Text('Add'),
          ),
        ],
      ),
    );
    ctrl.dispose();
    if (created != null && mounted) {
      setState(() {
        _category = created;
        _categoryTouched = true;
      });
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
          SnackBar(content: Text('Could not save transaction: $e')),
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
        title: const Text('Delete Transaction'),
        content: Text(
          'Delete "${widget.existing!.purpose}" (${AppFormatters.formatCurrency(widget.existing!.amount)})?\nAll running balances will be recalculated.',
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

  @override
  Widget build(BuildContext context) {
    final categories = widget.ledgerService.categories.toSet().toList();
    if (!categories.contains(_category)) {
      categories.add(_category);
    }
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;

    return Padding(
      padding: EdgeInsets.fromLTRB(16, 16, 16, bottomInset + 20),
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
                      _isEditing ? 'Edit Transaction' : 'Add Transaction',
                      style: Theme.of(context).textTheme.titleLarge?.copyWith(
                            fontWeight: FontWeight.w800,
                          ),
                    ),
                  ),
                  if (_isEditing)
                    IconButton(
                      onPressed: _saving ? null : _confirmDelete,
                      icon: const Icon(Icons.delete_outline, color: AppTheme.debitRed),
                      tooltip: 'Delete transaction',
                    ),
                  IconButton(
                    onPressed: () => Navigator.pop(context),
                    icon: const Icon(Icons.close),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              SegmentedButton<String>(
                segments: const [
                  ButtonSegment(
                    value: AppConstants.typeDebit,
                    label: Text('Debit (Expense)'),
                    icon: Icon(Icons.arrow_upward_rounded),
                  ),
                  ButtonSegment(
                    value: AppConstants.typeCredit,
                    label: Text('Credit (Income)'),
                    icon: Icon(Icons.arrow_downward_rounded),
                  ),
                ],
                selected: {_txType},
                onSelectionChanged: (val) => setState(() => _txType = val.first),
              ),
              const SizedBox(height: 12),
              SegmentedButton<String>(
                segments: const [
                  ButtonSegment(
                    value: AppConstants.sourceAccount,
                    label: Text('Bank Account'),
                    icon: Icon(Icons.account_balance_outlined),
                  ),
                  ButtonSegment(
                    value: AppConstants.sourceCash,
                    label: Text('Cash Wallet'),
                    icon: Icon(Icons.payments_outlined),
                  ),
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
              const SizedBox(height: 14),
              TextFormField(
                controller: _amountCtrl,
                keyboardType: const TextInputType.numberWithOptions(decimal: true),
                decoration: InputDecoration(
                  labelText: 'Amount',
                  prefixText: '${widget.ledgerService.settings.currency} ',
                  hintText: '0.00',
                ),
                validator: (val) {
                  final parsed = double.tryParse((val ?? '').replaceAll(',', '').trim());
                  if (parsed == null || parsed <= 0) {
                    return 'Enter an amount greater than zero.';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 12),
              TextFormField(
                controller: _purposeCtrl,
                textCapitalization: TextCapitalization.sentences,
                decoration: const InputDecoration(
                  labelText: 'Purpose / Description',
                  hintText: 'e.g., Blinkit groceries, Swiggy dinner, Salary',
                ),
                onChanged: _onPurposeChanged,
                validator: (val) {
                  if (val == null || val.trim().isEmpty) {
                    return 'Please enter a purpose or description.';
                  }
                  return null;
                },
              ),
              if (_needsFirstInitialBalance) ...[
                const SizedBox(height: 12),
                TextFormField(
                  controller: _prevBalCtrl,
                  keyboardType: const TextInputType.numberWithOptions(decimal: true),
                  decoration: InputDecoration(
                    labelText: 'Starting $_source Balance (First Entry)',
                    prefixText: '${widget.ledgerService.settings.currency} ',
                  ),
                ),
              ],
              const SizedBox(height: 12),
              InkWell(
                onTap: _pickDate,
                borderRadius: BorderRadius.circular(12),
                child: InputDecorator(
                  decoration: const InputDecoration(
                    labelText: 'Transaction Date',
                    suffixIcon: Icon(Icons.calendar_today_outlined),
                  ),
                  child: Text(
                    AppFormatters.formatDisplayDate(AppFormatters.toIsoDate(_selectedDate)),
                  ),
                ),
              ),
              const SizedBox(height: 12),
              Text(
                'Type of Payment',
                style: Theme.of(context).textTheme.labelLarge,
              ),
              const SizedBox(height: 6),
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
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: DropdownButtonFormField<String>(
                      initialValue: _category,
                      decoration: const InputDecoration(labelText: 'Category'),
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
                  const SizedBox(width: 8),
                  IconButton.filledTonal(
                    onPressed: _addNewCategoryDialog,
                    icon: const Icon(Icons.add),
                    tooltip: 'Create new category',
                  ),
                ],
              ),
              const SizedBox(height: 18),
              FilledButton.icon(
                onPressed: _saving ? null : _save,
                icon: Icon(_isEditing ? Icons.save_outlined : Icons.check_circle_outline),
                label: Text(_saving
                    ? 'Saving...'
                    : (_isEditing ? 'Save Changes' : 'Save Transaction')),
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

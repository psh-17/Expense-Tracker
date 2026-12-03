import 'package:material_ui/material_ui.dart';

/// Reusable numeric prompt dialog that safely disposes its TextEditingController
/// only when its State unmounts (after dialog close animation completes).
class AmountPromptDialog extends StatefulWidget {
  const AmountPromptDialog({
    super.key,
    required this.title,
    required this.initialValue,
    required this.currencySymbol,
  });

  final String title;
  final double initialValue;
  final String currencySymbol;

  static Future<double?> show(
    BuildContext context, {
    required String title,
    required double initialValue,
    required String currencySymbol,
  }) {
    return showDialog<double>(
      context: context,
      builder: (_) => AmountPromptDialog(
        title: title,
        initialValue: initialValue,
        currencySymbol: currencySymbol,
      ),
    );
  }

  @override
  State<AmountPromptDialog> createState() => _AmountPromptDialogState();
}

class _AmountPromptDialogState extends State<AmountPromptDialog> {
  late final TextEditingController _ctrl;

  @override
  void initState() {
    super.initState();
    _ctrl = TextEditingController(text: widget.initialValue.toStringAsFixed(2));
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(widget.title),
      content: TextField(
        controller: _ctrl,
        keyboardType: const TextInputType.numberWithOptions(decimal: true),
        autofocus: true,
        decoration: InputDecoration(
          prefixText: '${widget.currencySymbol} ',
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: () {
            final val = double.tryParse(_ctrl.text.replaceAll(',', '').trim());
            if (val != null) Navigator.pop(context, val);
          },
          child: const Text('Save'),
        ),
      ],
    );
  }
}

/// Reusable text prompt dialog that safely owns and disposes its TextEditingController.
class TextPromptDialog extends StatefulWidget {
  const TextPromptDialog({
    super.key,
    required this.title,
    required this.label,
    required this.hint,
    required this.confirmLabel,
  });

  final String title;
  final String label;
  final String hint;
  final String confirmLabel;

  static Future<String?> show(
    BuildContext context, {
    required String title,
    required String label,
    required String hint,
    String confirmLabel = 'Add',
  }) {
    return showDialog<String>(
      context: context,
      builder: (_) => TextPromptDialog(
        title: title,
        label: label,
        hint: hint,
        confirmLabel: confirmLabel,
      ),
    );
  }

  @override
  State<TextPromptDialog> createState() => _TextPromptDialogState();
}

class _TextPromptDialogState extends State<TextPromptDialog> {
  final _ctrl = TextEditingController();

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(widget.title),
      content: TextField(
        controller: _ctrl,
        autofocus: true,
        textCapitalization: TextCapitalization.words,
        decoration: InputDecoration(
          labelText: widget.label,
          hintText: widget.hint,
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: () {
            final raw = _ctrl.text.trim();
            if (raw.isNotEmpty) Navigator.pop(context, raw);
          },
          child: Text(widget.confirmLabel),
        ),
      ],
    );
  }
}

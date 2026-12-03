import 'dart:math' as math;
import 'dart:ui' as ui;

import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../config/app_constants.dart';
import '../services/ledger_service.dart';
import '../theme/app_theme.dart';
import '../utils/formatters.dart';

/// Clean, scannable Analytics screen with period/wallet filters,
/// Income vs Spending bar chart, Category donut chart, and Who/Wallet breakdowns.
class AnalyticsScreen extends StatefulWidget {
  const AnalyticsScreen({
    super.key,
    required this.ledgerService,
  });

  final LedgerService ledgerService;

  @override
  State<AnalyticsScreen> createState() => _AnalyticsScreenState();
}

class _AnalyticsScreenState extends State<AnalyticsScreen> {
  String _source = 'All';
  String _periodMode = 'all'; // 'all', 'monthly', 'yearly'
  String? _periodValue;

  static const List<Color> _palette = [
    Color(0xFF2563EB),
    Color(0xFF16A34A),
    Color(0xFFD97706),
    Color(0xFFDC2626),
    Color(0xFF7C3AED),
    Color(0xFF0891B2),
    Color(0xFFDB2777),
    Color(0xFF4F46E5),
  ];

  String _formatPeriodLabel(String mode, String value) {
    if (mode == 'monthly') {
      try {
        return DateFormat('MMM yyyy').format(DateTime.parse('$value-01'));
      } catch (_) {}
    }
    return value;
  }

  @override
  Widget build(BuildContext context) {
    final availableMonths = widget.ledgerService.getAvailableMonths(source: _source);
    final availableYears = widget.ledgerService.getAvailableYears(source: _source);

    String? activePeriodValue = _periodValue;
    if (_periodMode == 'monthly') {
      if (activePeriodValue == null || !availableMonths.contains(activePeriodValue)) {
        activePeriodValue = availableMonths.first;
      }
    } else if (_periodMode == 'yearly') {
      if (activePeriodValue == null || !availableYears.contains(activePeriodValue)) {
        activePeriodValue = availableYears.first;
      }
    } else {
      activePeriodValue = null;
    }

    final snapshot = widget.ledgerService.getAnalytics(
      source: _source,
      periodMode: _periodMode,
      periodValue: activePeriodValue,
    );
    final currency = snapshot.currency;
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final creditColor = isDark ? AppTheme.creditGreenLight : AppTheme.creditGreen;
    final debitColor = isDark ? AppTheme.debitRedLight : AppTheme.debitRed;

    return RefreshIndicator(
      onRefresh: widget.ledgerService.refresh,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(12, 12, 12, 88),
        children: [
          // Period & Wallet Filter Row
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(
              children: [
                for (final mode in [
                  ('all', 'All Time'),
                  ('monthly', 'Monthly'),
                  ('yearly', 'Yearly'),
                ])
                  Padding(
                    padding: const EdgeInsets.only(right: 6),
                    child: ChoiceChip(
                      label: Text(mode.$2),
                      selected: _periodMode == mode.$1,
                      onSelected: (_) {
                        setState(() {
                          _periodMode = mode.$1;
                          _periodValue = mode.$1 == 'monthly'
                              ? availableMonths.first
                              : (mode.$1 == 'yearly' ? availableYears.first : null);
                        });
                      },
                    ),
                  ),
                const SizedBox(width: 4),
                for (final src in [
                  ('All', 'All Wallets'),
                  (AppConstants.sourceAccount, 'Bank'),
                  (AppConstants.sourceCash, 'Cash'),
                ])
                  Padding(
                    padding: const EdgeInsets.only(right: 6),
                    child: ChoiceChip(
                      label: Text(src.$2),
                      selected: _source == src.$1,
                      onSelected: (_) => setState(() => _source = src.$1),
                    ),
                  ),
              ],
            ),
          ),

          if (_periodMode != 'all') ...[
            const SizedBox(height: 8),
            DropdownButtonFormField<String>(
              initialValue: activePeriodValue,
              isDense: true,
              decoration: InputDecoration(
                labelText: _periodMode == 'monthly' ? 'Select Month' : 'Select Year',
                contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
              ),
              items: (_periodMode == 'monthly' ? availableMonths : availableYears)
                  .map(
                    (val) => DropdownMenuItem(
                      value: val,
                      child: Text(_formatPeriodLabel(_periodMode, val)),
                    ),
                  )
                  .toList(),
              onChanged: (val) {
                if (val != null) setState(() => _periodValue = val);
              },
            ),
          ],

          const SizedBox(height: 12),

          // Summary KPI Card
          Card(
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 14),
              child: Row(
                children: [
                  Expanded(
                    child: _AnalyticsKpi(
                      label: 'Income',
                      value: AppFormatters.formatCurrency(
                        snapshot.totalIncome,
                        symbol: currency,
                        decimals: 0,
                      ),
                      color: creditColor,
                    ),
                  ),
                  Expanded(
                    child: _AnalyticsKpi(
                      label: 'Spent',
                      value: AppFormatters.formatCurrency(
                        snapshot.totalSpent,
                        symbol: currency,
                        decimals: 0,
                      ),
                      color: debitColor,
                    ),
                  ),
                  Expanded(
                    child: _AnalyticsKpi(
                      label: 'Net Saved',
                      value: AppFormatters.formatCurrency(
                        snapshot.netSaved,
                        symbol: currency,
                        decimals: 0,
                      ),
                      color: snapshot.netSaved >= 0 ? creditColor : debitColor,
                    ),
                  ),
                ],
              ),
            ),
          ),

          const SizedBox(height: 12),

          if (snapshot.transactionCount == 0)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  children: [
                    const Icon(Icons.insights_outlined, size: 42),
                    const SizedBox(height: 10),
                    Text(
                      'No data for this period yet',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const SizedBox(height: 4),
                    const Text(
                      'Add transactions on Home or switch the period filter above.',
                      textAlign: TextAlign.center,
                    ),
                  ],
                ),
              ),
            )
          else ...[
            // Monthly Income vs Spending Chart
            if (snapshot.monthlySeries.isNotEmpty) ...[
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              'Income vs Spending',
                              style: Theme.of(context).textTheme.titleMedium?.copyWith(
                                    fontWeight: FontWeight.w800,
                                  ),
                            ),
                          ),
                          _LegendDot(label: 'Income', color: creditColor),
                          const SizedBox(width: 10),
                          _LegendDot(label: 'Spent', color: debitColor),
                        ],
                      ),
                      const SizedBox(height: 14),
                      SizedBox(
                        height: 170,
                        width: double.infinity,
                        child: CustomPaint(
                          painter: _MonthlyBarChartPainter(
                            series: snapshot.monthlySeries,
                            incomeColor: creditColor,
                            spentColor: debitColor,
                            labelColor: Theme.of(context).colorScheme.onSurfaceVariant,
                            gridColor: Theme.of(context).colorScheme.outlineVariant,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 12),
            ],

            // Spending by Category Donut + Breakdown
            Card(
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Spending by Category',
                      style: Theme.of(context).textTheme.titleMedium?.copyWith(
                            fontWeight: FontWeight.w800,
                          ),
                    ),
                    const SizedBox(height: 12),
                    if (snapshot.categories.isEmpty)
                      const Padding(
                        padding: EdgeInsets.symmetric(vertical: 12),
                        child: Text('No expense entries in this period.'),
                      )
                    else ...[
                      Center(
                        child: SizedBox(
                          width: 164,
                          height: 164,
                          child: CustomPaint(
                            painter: _CategoryDonutPainter(
                              categories: snapshot.categories,
                              palette: _palette,
                              trackColor: Theme.of(context).colorScheme.surfaceContainerHighest,
                            ),
                            child: Center(
                              child: Column(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  Text(
                                    'SPENT',
                                    style: Theme.of(context).textTheme.labelSmall?.copyWith(
                                          color: Theme.of(context).colorScheme.onSurfaceVariant,
                                        ),
                                  ),
                                  Text(
                                    AppFormatters.formatCurrency(
                                      snapshot.totalSpent,
                                      symbol: currency,
                                      decimals: 0,
                                    ),
                                    style: Theme.of(context).textTheme.titleSmall?.copyWith(
                                          fontWeight: FontWeight.w800,
                                        ),
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(height: 14),
                      for (var i = 0; i < snapshot.categories.length; i++)
                        Padding(
                          padding: const EdgeInsets.only(bottom: 10),
                          child: _ProgressBreakdownRow(
                            label: snapshot.categories[i].name,
                            amountText: AppFormatters.formatCurrency(
                              snapshot.categories[i].amount,
                              symbol: currency,
                            ),
                            pctText: '${snapshot.categories[i].percentage.toStringAsFixed(1)}%',
                            ratio: (snapshot.categories[i].percentage / 100).clamp(0.0, 1.0),
                            color: _palette[i % _palette.length],
                          ),
                        ),
                    ],
                  ],
                ),
              ),
            ),

            const SizedBox(height: 12),

            // Personal / Family / Grandparent's Breakdown
            Card(
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Who Expenses Were For',
                      style: Theme.of(context).textTheme.titleMedium?.copyWith(
                            fontWeight: FontWeight.w800,
                          ),
                    ),
                    const SizedBox(height: 12),
                    for (var i = 0; i < snapshot.paymentTypes.length; i++)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 10),
                        child: _ProgressBreakdownRow(
                          label: snapshot.paymentTypes[i].name,
                          amountText: AppFormatters.formatCurrency(
                            snapshot.paymentTypes[i].spent,
                            symbol: currency,
                          ),
                          pctText: '${snapshot.paymentTypes[i].percentage.toStringAsFixed(1)}%',
                          ratio: (snapshot.paymentTypes[i].percentage / 100).clamp(0.0, 1.0),
                          color: _palette[i % _palette.length],
                        ),
                      ),
                  ],
                ),
              ),
            ),

            if (_source == 'All') ...[
              const SizedBox(height: 12),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Bank vs Cash',
                        style: Theme.of(context).textTheme.titleMedium?.copyWith(
                              fontWeight: FontWeight.w800,
                            ),
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          Expanded(
                            child: _WalletBreakdownTile(
                              title: 'Bank Account',
                              incomeText: AppFormatters.formatCurrency(
                                snapshot.bankIncome,
                                symbol: currency,
                                decimals: 0,
                              ),
                              spentText: AppFormatters.formatCurrency(
                                snapshot.bankSpent,
                                symbol: currency,
                                decimals: 0,
                              ),
                              accent: Theme.of(context).colorScheme.primary,
                            ),
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            child: _WalletBreakdownTile(
                              title: 'Cash Wallet',
                              incomeText: AppFormatters.formatCurrency(
                                snapshot.cashIncome,
                                symbol: currency,
                                decimals: 0,
                              ),
                              spentText: AppFormatters.formatCurrency(
                                snapshot.cashSpent,
                                symbol: currency,
                                decimals: 0,
                              ),
                              accent: isDark ? AppTheme.cashAmberLight : AppTheme.cashAmber,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ],
        ],
      ),
    );
  }
}

class _AnalyticsKpi extends StatelessWidget {
  const _AnalyticsKpi({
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
        const SizedBox(height: 3),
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

class _LegendDot extends StatelessWidget {
  const _LegendDot({required this.label, required this.color});

  final String label;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 9,
          height: 9,
          decoration: BoxDecoration(color: color, shape: BoxShape.circle),
        ),
        const SizedBox(width: 4),
        Text(label, style: Theme.of(context).textTheme.bodySmall),
      ],
    );
  }
}

class _ProgressBreakdownRow extends StatelessWidget {
  const _ProgressBreakdownRow({
    required this.label,
    required this.amountText,
    required this.pctText,
    required this.ratio,
    required this.color,
  });

  final String label;
  final String amountText;
  final String pctText;
  final double ratio;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Container(
              width: 10,
              height: 10,
              decoration: BoxDecoration(color: color, shape: BoxShape.circle),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                label,
                style: Theme.of(context).textTheme.bodyMedium?.copyWith(fontWeight: FontWeight.w600),
              ),
            ),
            Text(
              '$amountText  ($pctText)',
              style: Theme.of(context).textTheme.bodySmall?.copyWith(fontWeight: FontWeight.w700),
            ),
          ],
        ),
        const SizedBox(height: 5),
        ClipRRect(
          borderRadius: BorderRadius.circular(999),
          child: LinearProgressIndicator(
            value: ratio,
            minHeight: 7,
            color: color,
            backgroundColor: color.withValues(alpha: 0.14),
          ),
        ),
      ],
    );
  }
}

class _WalletBreakdownTile extends StatelessWidget {
  const _WalletBreakdownTile({
    required this.title,
    required this.incomeText,
    required this.spentText,
    required this.accent,
  });

  final String title;
  final String incomeText;
  final String spentText;
  final Color accent;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: accent.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(12),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            title,
            style: TextStyle(fontWeight: FontWeight.w800, fontSize: 12, color: accent),
          ),
          const SizedBox(height: 6),
          Text('In: $incomeText', style: Theme.of(context).textTheme.bodySmall),
          Text('Out: $spentText', style: Theme.of(context).textTheme.bodySmall),
        ],
      ),
    );
  }
}

class _MonthlyBarChartPainter extends CustomPainter {
  _MonthlyBarChartPainter({
    required this.series,
    required this.incomeColor,
    required this.spentColor,
    required this.labelColor,
    required this.gridColor,
  });

  final List<MonthlyMetric> series;
  final Color incomeColor;
  final Color spentColor;
  final Color labelColor;
  final Color gridColor;

  @override
  void paint(Canvas canvas, Size size) {
    if (series.isEmpty) return;
    const bottomPad = 24.0;
    const topPad = 8.0;
    final chartHeight = size.height - bottomPad - topPad;
    if (chartHeight <= 0) return;

    var maxVal = 0.0;
    for (final m in series) {
      if (m.income > maxVal) maxVal = m.income;
      if (m.spent > maxVal) maxVal = m.spent;
    }
    if (maxVal <= 0) maxVal = 1.0;

    final gridPaint = Paint()
      ..color = gridColor.withValues(alpha: 0.45)
      ..strokeWidth = 1;
    for (var i = 0; i <= 2; i++) {
      final y = topPad + (chartHeight / 2) * i;
      canvas.drawLine(Offset(0, y), Offset(size.width, y), gridPaint);
    }

    final groupWidth = size.width / series.length;
    final barWidth = math.min(18.0, (groupWidth * 0.32).clamp(6.0, 18.0));
    final incomePaint = Paint()..color = incomeColor;
    final spentPaint = Paint()..color = spentColor;

    for (var i = 0; i < series.length; i++) {
      final m = series[i];
      final cx = groupWidth * i + groupWidth / 2;

      final incomeH = (m.income / maxVal) * chartHeight;
      final spentH = (m.spent / maxVal) * chartHeight;

      if (incomeH > 0) {
        final rect = RRect.fromRectAndCorners(
          Rect.fromLTWH(cx - barWidth - 2, topPad + chartHeight - incomeH, barWidth, incomeH),
          topLeft: const Radius.circular(4),
          topRight: const Radius.circular(4),
        );
        canvas.drawRRect(rect, incomePaint);
      }

      if (spentH > 0) {
        final rect = RRect.fromRectAndCorners(
          Rect.fromLTWH(cx + 2, topPad + chartHeight - spentH, barWidth, spentH),
          topLeft: const Radius.circular(4),
          topRight: const Radius.circular(4),
        );
        canvas.drawRRect(rect, spentPaint);
      }

      final tp = TextPainter(
        text: TextSpan(
          text: m.label,
          style: TextStyle(color: labelColor, fontSize: 11, fontWeight: FontWeight.w600),
        ),
        textDirection: ui.TextDirection.ltr,
      )..layout();
      tp.paint(canvas, Offset(cx - tp.width / 2, size.height - bottomPad + 6));
    }
  }

  @override
  bool shouldRepaint(covariant _MonthlyBarChartPainter oldDelegate) =>
      oldDelegate.series != series ||
      oldDelegate.incomeColor != incomeColor ||
      oldDelegate.spentColor != spentColor;
}

class _CategoryDonutPainter extends CustomPainter {
  _CategoryDonutPainter({
    required this.categories,
    required this.palette,
    required this.trackColor,
  });

  final List<CategoryShare> categories;
  final List<Color> palette;
  final Color trackColor;

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final radius = (math.min(size.width, size.height) / 2) - 14;
    const strokeWidth = 22.0;

    final trackPaint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = strokeWidth
      ..color = trackColor;
    canvas.drawCircle(center, radius, trackPaint);

    final total = categories.fold<double>(0.0, (sum, c) => sum + c.amount);
    if (total <= 0) return;

    var startAngle = -math.pi / 2;
    final rect = Rect.fromCircle(center: center, radius: radius);

    for (var i = 0; i < categories.length; i++) {
      final sweep = (categories[i].amount / total) * math.pi * 2;
      final paint = Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = strokeWidth
        ..strokeCap = StrokeCap.butt
        ..color = palette[i % palette.length];
      canvas.drawArc(rect, startAngle, sweep, false, paint);
      startAngle += sweep;
    }
  }

  @override
  bool shouldRepaint(covariant _CategoryDonutPainter oldDelegate) =>
      oldDelegate.categories != categories;
}

import 'package:material_ui/material_ui.dart';

import 'config/app_constants.dart';
import 'data/repository_factory.dart';
import 'screens/home_shell.dart';
import 'services/ledger_service.dart';
import 'services/sync_export_service.dart';
import 'theme/app_theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final repository = createDefaultRepository();
  final ledgerService = LedgerService(repository);
  await ledgerService.initialize();
  final syncService = SyncExportService(ledgerService);

  runApp(
    ExpenseTrackerMobileApp(
      ledgerService: ledgerService,
      syncService: syncService,
    ),
  );
}

/// Root widget that only rebuilds MaterialApp when theme mode actually changes,
/// keeping Navigator, modals, and routes stable during data edits.
class ExpenseTrackerMobileApp extends StatefulWidget {
  const ExpenseTrackerMobileApp({
    super.key,
    required this.ledgerService,
    required this.syncService,
  });

  final LedgerService ledgerService;
  final SyncExportService syncService;

  @override
  State<ExpenseTrackerMobileApp> createState() => _ExpenseTrackerMobileAppState();
}

class _ExpenseTrackerMobileAppState extends State<ExpenseTrackerMobileApp> {
  late bool _isDark;

  @override
  void initState() {
    super.initState();
    _isDark = widget.ledgerService.settings.isDarkTheme;
    widget.ledgerService.addListener(_onLedgerChanged);
  }

  @override
  void didUpdateWidget(covariant ExpenseTrackerMobileApp oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.ledgerService != widget.ledgerService) {
      oldWidget.ledgerService.removeListener(_onLedgerChanged);
      _isDark = widget.ledgerService.settings.isDarkTheme;
      widget.ledgerService.addListener(_onLedgerChanged);
    }
  }

  @override
  void dispose() {
    widget.ledgerService.removeListener(_onLedgerChanged);
    super.dispose();
  }

  void _onLedgerChanged() {
    final nextDark = widget.ledgerService.settings.isDarkTheme;
    if (nextDark != _isDark && mounted) {
      setState(() => _isDark = nextDark);
    }
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: AppConstants.appName,
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light(),
      darkTheme: AppTheme.dark(),
      themeMode: _isDark ? ThemeMode.dark : ThemeMode.light,
      home: HomeShell(
        ledgerService: widget.ledgerService,
        syncService: widget.syncService,
      ),
    );
  }
}

import 'package:material_ui/material_ui.dart';

import 'config/app_constants.dart';
import 'data/database_helper.dart';
import 'screens/home_shell.dart';
import 'services/ledger_service.dart';
import 'services/sync_export_service.dart';
import 'theme/app_theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final dbHelper = DatabaseHelper();
  final ledgerService = LedgerService(dbHelper);
  await ledgerService.initialize();
  final syncService = SyncExportService(ledgerService);

  runApp(
    ExpenseTrackerMobileApp(
      ledgerService: ledgerService,
      syncService: syncService,
    ),
  );
}

/// Root widget wiring light/dark themes and reactive ledger state.
class ExpenseTrackerMobileApp extends StatelessWidget {
  const ExpenseTrackerMobileApp({
    super.key,
    required this.ledgerService,
    required this.syncService,
  });

  final LedgerService ledgerService;
  final SyncExportService syncService;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: ledgerService,
      builder: (context, _) {
        final isDark = ledgerService.settings.isDarkTheme;
        return MaterialApp(
          title: AppConstants.appName,
          debugShowCheckedModeBanner: false,
          theme: AppTheme.light(),
          darkTheme: AppTheme.dark(),
          themeMode: isDark ? ThemeMode.dark : ThemeMode.light,
          home: HomeShell(
            ledgerService: ledgerService,
            syncService: syncService,
          ),
        );
      },
    );
  }
}

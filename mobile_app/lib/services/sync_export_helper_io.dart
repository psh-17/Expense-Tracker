import 'dart:convert';
import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

Future<String> createTempExportFilePath(String filename) async {
  final tempDir = await getTemporaryDirectory();
  final exportDir = Directory(p.join(tempDir.path, 'expense_tracker_exports'));
  if (!await exportDir.exists()) {
    await exportDir.create(recursive: true);
  }
  return p.join(exportDir.path, filename);
}

Future<void> shareExportFilePath(String filePath, String text) async {
  await SharePlus.instance.share(
    ShareParams(
      files: [XFile(filePath)],
      text: text,
    ),
  );
}

Future<void> shareExportTextFile({
  required String filename,
  required String content,
  required String mimeType,
  required String shareText,
}) async {
  final filePath = await createTempExportFilePath(filename);
  await File(filePath).writeAsString(content, encoding: utf8);
  await shareExportFilePath(filePath, shareText);
}

Future<String> readPickedPlatformFileAsString(PlatformFile picked) async {
  final bytes = await picked.readAsBytes();
  return utf8.decode(bytes);
}

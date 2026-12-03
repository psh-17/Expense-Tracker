import 'dart:convert';
import 'dart:js_interop';
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:web/web.dart' as web;

Future<String> createTempExportFilePath(String filename) async {
  throw UnsupportedError('Temporary file paths are not used on Web.');
}

Future<void> shareExportFilePath(String filePath, String text) async {
  throw UnsupportedError('File path sharing is not used on Web.');
}

Future<void> shareExportTextFile({
  required String filename,
  required String content,
  required String mimeType,
  required String shareText,
}) async {
  final bytes = Uint8List.fromList(utf8.encode(content));
  final blob = web.Blob(
    [bytes.toJS].toJS,
    web.BlobPropertyBag(type: mimeType),
  );
  final url = web.URL.createObjectURL(blob);
  final anchor = web.document.createElement('a') as web.HTMLAnchorElement
    ..href = url
    ..download = filename
    ..style.display = 'none';
  web.document.body?.append(anchor);
  anchor.click();
  anchor.remove();
  web.URL.revokeObjectURL(url);
}

Future<String> readPickedPlatformFileAsString(PlatformFile picked) async {
  final bytes = await picked.readAsBytes();
  return utf8.decode(bytes);
}

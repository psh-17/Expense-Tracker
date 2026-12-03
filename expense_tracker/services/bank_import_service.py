"""
Bank statement and transaction document import engine.
Parses Excel (.xlsx, .xls), CSV, and TSV files with auto-detection of columns,
flexible date parsing, smart categorization, and duplicate detection.
"""

from collections import Counter
import csv
import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, Any

import openpyxl
from openpyxl.utils import column_index_from_string
from openpyxl.utils.datetime import CALENDAR_MAC_1904, CALENDAR_WINDOWS_1900, from_excel

from expense_tracker.config import DEFAULT_CATEGORY, DEFAULT_PAYMENT_TYPE, PAYMENT_TYPES, TRANSACTION_CATEGORIES
from expense_tracker.models.database import DatabaseManager
from expense_tracker.models.transaction import Transaction
from expense_tracker.utils.categorizer import infer_category_from_text, infer_payment_and_category


def guess_category_and_type(
    description: str,
    default_type: str = "Debit",
    default_category: str = DEFAULT_PAYMENT_TYPE,
) -> Tuple[str, str, str, str]:
    """
    Infers (payment_type, category, purpose, transaction_type) from text narration/description.
    """
    return infer_payment_and_category(
        description,
        default_type=default_type,
        default_payment_type=default_category,
    )


def parse_date_string(raw: Any) -> Optional[str]:
    """
    Tries multiple standard date formats (including timestamps and 2-digit years)
    to convert into ISO YYYY-MM-DD.
    """
    if raw is None:
        return None

    if isinstance(raw, (datetime, date)):
        return raw.strftime("%Y-%m-%d")

    raw_str = " ".join(str(raw).strip().split())
    if not raw_str:
        return None

    # Handle ISO YYYY-MM-DD or datetime with space/T
    if re.match(r"^\d{4}-\d{2}-\d{2}(?:[T\s].*)?$", raw_str):
        return raw_str[:10]

    formats = (
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%d.%m.%Y",
        "%Y/%m/%d",
        "%d-%b-%Y",
        "%d-%B-%Y",
        "%d/%b/%Y",
        "%d %b %Y",
        "%d %B %Y",
        "%d %b, %Y",
        "%d %B, %Y",
        "%d-%m-%y",
        "%d/%m/%y",
        "%d.%m.%y",
        "%d-%b-%y",
        "%d-%B-%y",
        "%m/%d/%Y",
        "%m-%d-%Y",
        "%b %d, %Y",
        "%B %d, %Y",
        "%d-%m-%Y %H:%M:%S",
        "%d/%m/%Y %H:%M:%S",
        "%d-%m-%Y %H:%M",
        "%d/%m/%Y %H:%M",
        "%d-%b-%Y %H:%M:%S",
        "%d/%m/%Y %I:%M:%S %p",
    )

    for fmt in formats:
        try:
            return datetime.strptime(raw_str, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue

    # If timestamp follows a date token (e.g. "01-Nov-2026 09:15 AM"), try leading date chunk
    first_token = raw_str.split(" ", 1)[0]
    if first_token != raw_str:
        for fmt in formats[:20]:
            try:
                return datetime.strptime(first_token, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue

    return None


def extract_reference_number(
    raw_purpose: str,
    explicit_ref: Any = None,
    cheque_no: Any = None,
) -> Optional[str]:
    """
    Extract a unique bank transaction reference (UTR / RRN / UPI ref / cheque no)
    from explicit columns or structured narration text. Returns None if unavailable.
    """
    for candidate in (explicit_ref, cheque_no):
        if candidate is None:
            continue
        text = str(candidate).strip()
        if text and text.lower() not in ("na", "n/a", "nil", "none", "-") and not re.fullmatch(r"0+", text):
            return text

    narration = (raw_purpose or "").strip()
    if not narration:
        return None

    # 1. UPI / IMPS gateway alphanumeric transaction IDs (e.g. IBLa58a43e5d..., PTM453f2c87..., PPPL...)
    upi_hash = re.search(r"\b(?:[A-Za-z]{2,5}[0-9a-fA-F]{12,}|PPPL[0-9a-zA-Z]{10,})\b", narration)
    if upi_hash:
        return upi_hash.group(0)

    # 2. Numeric 12-to-22 digit RRN / UTR numbers (common in UPI, IMPS, NFS/ATM, VIN)
    rrn_match = re.search(r"\b\d{12,22}\b", narration)
    if rrn_match:
        return rrn_match.group(0)

    return None


class BankImportService:
    """
    Parses bank transaction documents and imports them into the SQLite database.
    """

    def __init__(self, db: DatabaseManager):
        self.db = db

    def parse_file(self, file_path: Path) -> List[Transaction]:
        """
        Parses Excel (.xlsx) or CSV file and returns list of candidate Transaction objects.
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        ext = file_path.suffix.lower()
        if ext in [".xlsx", ".xlsm", ".xltx"]:
            return self._parse_excel(file_path)
        elif ext == ".xls":
            return self._parse_legacy_xls(file_path)
        elif ext in [".csv", ".tsv", ".txt"]:
            return self._parse_csv(file_path)
        else:
            raise ValueError(f"Unsupported file format '{ext}'. Please provide an Excel (.xlsx/.xls) or CSV (.csv) file.")

    def _parse_legacy_xls(self, file_path: Path) -> List[Transaction]:
        """Parse legacy binary .xls workbooks via Excel COM on Windows when available."""
        # Handle mislabeled ZIP/CSV/HTML files saved with .xls extension
        if zipfile.is_zipfile(file_path):
            return self._parse_excel(file_path)

        if os.name == "nt":
            fd, tmp_name = tempfile.mkstemp(suffix=".xlsx")
            os.close(fd)
            tmp_xlsx = Path(tmp_name)
            try:
                tmp_xlsx.unlink(missing_ok=True)
                src_escaped = str(file_path.resolve()).replace("'", "''")
                dst_escaped = str(tmp_xlsx.resolve()).replace("'", "''")
                ps_script = (
                    "$e = New-Object -ComObject Excel.Application; "
                    "$e.Visible = $false; $e.DisplayAlerts = $false; "
                    f"$wb = $e.Workbooks.Open('{src_escaped}'); "
                    f"$wb.SaveAs('{dst_escaped}', 51); "
                    "$wb.Close($false); $e.Quit()"
                )
                res = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", ps_script],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if res.returncode == 0 and tmp_xlsx.exists() and zipfile.is_zipfile(tmp_xlsx):
                    return self._parse_excel(tmp_xlsx)
            finally:
                tmp_xlsx.unlink(missing_ok=True)

        raise ValueError(
            "Unable to read legacy .xls file. Please open it in Excel and save as .xlsx or .csv, then import again."
        )

    def _parse_excel(self, file_path: Path) -> List[Transaction]:
        had_openpyxl_sheets = False
        try:
            wb = openpyxl.load_workbook(str(file_path), data_only=True)
        except zipfile.BadZipFile:
            raise
        except Exception:
            if zipfile.is_zipfile(file_path):
                fallback_txs, found_zip_sheets = self._parse_xlsx_zip_fallback(file_path)
                if found_zip_sheets:
                    return fallback_txs
            raise

        try:
            candidate_sheets = []
            if wb.active is not None:
                candidate_sheets.append(wb.active)
            for sheet in wb.worksheets:
                if sheet is not None and sheet not in candidate_sheets:
                    candidate_sheets.append(sheet)

            for ws in candidate_sheets:
                if not hasattr(ws, "iter_rows"):
                    continue
                had_openpyxl_sheets = True
                all_rows = []
                for row in ws.iter_rows(values_only=True):
                    if any(cell is not None and str(cell).strip() != "" for cell in row):
                        all_rows.append(list(row))

                if all_rows:
                    parsed = self._process_raw_table(all_rows)
                    if parsed:
                        return parsed
        finally:
            wb.close()

        # Fallback for Strict Open XML or custom bank-generated .xlsx files where
        # openpyxl leaves wb.active/wb.worksheets empty despite worksheet XML existing.
        fallback_txs, found_zip_sheets = self._parse_xlsx_zip_fallback(file_path)
        if fallback_txs:
            return fallback_txs

        if not had_openpyxl_sheets and not found_zip_sheets:
            raise ValueError("The Excel workbook contains no readable worksheets.")

        return []

    @staticmethod
    def _local_tag(tag: str) -> str:
        return tag.split("}", 1)[-1]

    @classmethod
    def _collect_si_text(cls, elem: ET.Element) -> str:
        """Collect display text from <si> or <is>, skipping <rPh> phonetic runs."""
        parts: List[str] = []
        for child in elem:
            tag = cls._local_tag(child.tag)
            if tag == "t" and child.text is not None:
                parts.append(child.text)
            elif tag == "r":
                for sub in child:
                    if cls._local_tag(sub.tag) == "t" and sub.text is not None:
                        parts.append(sub.text)
        return "".join(parts)

    @classmethod
    def _read_xlsx_shared_strings(cls, zf: zipfile.ZipFile, name_lookup: Dict[str, str]) -> List[str]:
        sst_name = name_lookup.get("xl/sharedstrings.xml")
        if not sst_name:
            return []

        strings: List[str] = []
        root = ET.fromstring(zf.read(sst_name))
        for elem in root:
            if cls._local_tag(elem.tag) == "si":
                strings.append(cls._collect_si_text(elem))
        return strings

    @classmethod
    def _read_xlsx_date_style_indices(cls, zf: zipfile.ZipFile, name_lookup: Dict[str, str]) -> Set[int]:
        styles_name = name_lookup.get("xl/styles.xml")
        if not styles_name:
            return set()

        builtin_date_ids = {14, 15, 16, 17, 18, 19, 20, 21, 22, 45, 46, 47}
        custom_date_ids: Set[int] = set()
        date_xf_indices: Set[int] = set()

        root = ET.fromstring(zf.read(styles_name))
        for section in root:
            sec_tag = cls._local_tag(section.tag)
            if sec_tag == "numFmts":
                for fmt in section:
                    if cls._local_tag(fmt.tag) != "numFmt":
                        continue
                    try:
                        fmt_id = int(fmt.attrib.get("numFmtId", "-1"))
                    except ValueError:
                        continue
                    # Strip bracketed color/locale conditions like [Red], [$-409] before checking date tokens
                    code = re.sub(r'\[[^\]]*\]|"[^"]*"|\\.', "", fmt.attrib.get("formatCode", "")).lower()
                    if any(ch in code for ch in ("y", "d")) or ("m" in code and any(sep in code for sep in ("-", "/", ":"))):
                        custom_date_ids.add(fmt_id)
            elif sec_tag == "cellXfs":
                for idx, xf in enumerate(section):
                    if cls._local_tag(xf.tag) != "xf":
                        continue
                    try:
                        fmt_id = int(xf.attrib.get("numFmtId", "-1"))
                    except ValueError:
                        continue
                    if fmt_id in builtin_date_ids or fmt_id in custom_date_ids:
                        date_xf_indices.add(idx)
        return date_xf_indices

    @classmethod
    def _read_xlsx_epoch(cls, zf: zipfile.ZipFile, name_lookup: Dict[str, str]) -> Any:
        wb_name = name_lookup.get("xl/workbook.xml")
        if not wb_name:
            return CALENDAR_WINDOWS_1900
        try:
            root = ET.fromstring(zf.read(wb_name))
            for elem in root.iter():
                if cls._local_tag(elem.tag) == "workbookPr":
                    if elem.attrib.get("date1904", "").lower() in ("1", "true"):
                        return CALENDAR_MAC_1904
        except ET.ParseError:
            pass
        return CALENDAR_WINDOWS_1900

    @classmethod
    def _find_xlsx_worksheet_entries(
        cls,
        zf: zipfile.ZipFile,
        archive_names: List[str],
        name_lookup: Dict[str, str],
    ) -> List[str]:
        ordered: List[str] = []
        rels_name = name_lookup.get("xl/_rels/workbook.xml.rels")
        wb_name = name_lookup.get("xl/workbook.xml")
        if rels_name and wb_name:
            try:
                rels_root = ET.fromstring(zf.read(rels_name))
                rel_map: Dict[str, str] = {}
                for rel in rels_root:
                    rid = rel.attrib.get("Id")
                    target = rel.attrib.get("Target", "")
                    if rid and target:
                        norm = target.lstrip("/")
                        if not norm.lower().startswith("xl/"):
                            norm = f"xl/{norm}"
                        actual = name_lookup.get(norm.lower())
                        if actual and actual.lower().endswith(".xml"):
                            rel_map[rid] = actual

                wb_root = ET.fromstring(zf.read(wb_name))
                for elem in wb_root.iter():
                    if cls._local_tag(elem.tag) != "sheet":
                        continue
                    for attr_k, attr_v in elem.attrib.items():
                        if cls._local_tag(attr_k) == "id" and attr_v in rel_map:
                            entry = rel_map[attr_v]
                            if entry not in ordered:
                                ordered.append(entry)
            except ET.ParseError:
                pass

        remaining = [
            name
            for name in archive_names
            if name.lower().startswith("xl/worksheets/") and name.lower().endswith(".xml") and name not in ordered
        ]

        def _sort_key(name: str) -> Tuple[int, str]:
            match = re.search(r"sheet(\d+)\.xml$", name, flags=re.IGNORECASE)
            return (int(match.group(1)) if match else 999999, name.lower())

        return ordered + sorted(remaining, key=_sort_key)

    @classmethod
    def _extract_cell_value(
        cls,
        cell: ET.Element,
        shared_strings: List[str],
        date_style_indices: Set[int],
        epoch: Any,
    ) -> Any:
        cell_type = cell.attrib.get("t", "")
        if cell_type == "inlineStr":
            for child in cell:
                if cls._local_tag(child.tag) == "is":
                    return cls._collect_si_text(child)
            return cls._collect_si_text(cell)

        v_text: Optional[str] = None
        for child in cell:
            if cls._local_tag(child.tag) == "v":
                v_text = child.text
                break

        if v_text is None:
            return None

        if cell_type == "s":
            try:
                return shared_strings[int(v_text)]
            except (ValueError, IndexError):
                return v_text
        if cell_type in ("str", "d"):
            return v_text
        if cell_type == "b":
            return v_text in ("1", "true", "TRUE")
        if cell_type == "e":
            return None

        # Numeric cell: check if styled as Excel serial date
        style_attr = cell.attrib.get("s")
        if style_attr is not None:
            try:
                if int(style_attr) in date_style_indices:
                    return from_excel(float(v_text), epoch=epoch)
            except (ValueError, OverflowError):
                pass

        try:
            num = float(v_text)
            return int(num) if num.is_integer() and "." not in v_text else num
        except ValueError:
            return v_text

    def _parse_xlsx_zip_fallback(self, file_path: Path) -> Tuple[List[Transaction], bool]:
        """
        Parse worksheet XML directly from the .xlsx ZIP archive so Strict Open XML
        and non-standard bank exports succeed even when openpyxl sees 0 sheets.
        """
        with zipfile.ZipFile(str(file_path), "r") as zf:
            archive_names = zf.namelist()
            name_lookup = {name.lower(): name for name in archive_names}
            worksheet_entries = self._find_xlsx_worksheet_entries(zf, archive_names, name_lookup)
            if not worksheet_entries:
                return [], False

            shared_strings = self._read_xlsx_shared_strings(zf, name_lookup)
            date_style_indices = self._read_xlsx_date_style_indices(zf, name_lookup)
            epoch = self._read_xlsx_epoch(zf, name_lookup)

            for sheet_entry in worksheet_entries:
                try:
                    root = ET.fromstring(zf.read(sheet_entry))
                except ET.ParseError:
                    continue

                all_rows: List[List[Any]] = []
                for row_elem in root.iter():
                    if self._local_tag(row_elem.tag) != "row":
                        continue

                    row_map: Dict[int, Any] = {}
                    fallback_col = 0
                    for cell_elem in row_elem:
                        if self._local_tag(cell_elem.tag) != "c":
                            continue
                        ref = cell_elem.attrib.get("r", "")
                        col_match = re.match(r"^([A-Za-z]+)", ref)
                        if col_match:
                            col_idx = column_index_from_string(col_match.group(1)) - 1
                        else:
                            col_idx = fallback_col
                        fallback_col = col_idx + 1

                        row_map[col_idx] = self._extract_cell_value(
                            cell_elem, shared_strings, date_style_indices, epoch
                        )

                    if not row_map:
                        continue
                    max_col = max(row_map.keys())
                    row_list = [row_map.get(i) for i in range(max_col + 1)]
                    if any(cell is not None and str(cell).strip() != "" for cell in row_list):
                        all_rows.append(row_list)

                if all_rows:
                    parsed = self._process_raw_table(all_rows)
                    if parsed:
                        return parsed, True

            return [], True

    def _parse_csv(self, file_path: Path) -> List[Transaction]:
        all_rows = []
        # Try UTF-8 first, fallback to Latin-1
        for enc in ["utf-8-sig", "utf-8", "latin-1", "cp1252"]:
            try:
                with open(file_path, "r", encoding=enc) as f:
                    # Detect delimiter
                    sample = f.read(2048)
                    f.seek(0)
                    delimiter = ","
                    if "\t" in sample:
                        delimiter = "\t"
                    elif ";" in sample:
                        delimiter = ";"

                    reader = csv.reader(f, delimiter=delimiter)
                    for row in reader:
                        if any(c.strip() for c in row):
                            all_rows.append(row)
                break
            except UnicodeDecodeError:
                continue

        if not all_rows:
            return []

        return self._process_raw_table(all_rows)

    @staticmethod
    def _build_col_map(normalized: List[str]) -> Dict[str, int]:
        """Build column map from a normalized header row, preferring Transaction Date over Value Date."""
        col_map: Dict[str, int] = {}
        value_date_col: Optional[int] = None
        for c_idx, cell in enumerate(normalized):
            if not cell:
                continue
            if any(k in cell for k in ("transaction date", "tran date", "txn date", "txndate", "posting date")):
                if "date" not in col_map:
                    col_map["date"] = c_idx
            elif "value date" in cell:
                if value_date_col is None:
                    value_date_col = c_idx
            elif "date" in cell:
                if "date" not in col_map:
                    col_map["date"] = c_idx
            elif any(k in cell for k in ("credit/debit", "credit / debit", "debit/credit", "debit / credit", "cr/dr", "cr / dr", "dr/cr", "dr / cr")):
                if "type" not in col_map:
                    col_map["type"] = c_idx
            elif "debit" in cell or "withdrawal" in cell or re.search(r"\bdr\b", cell):
                if "debit" not in col_map:
                    col_map["debit"] = c_idx
            elif "credit" in cell or "deposit" in cell or re.search(r"\bcr\b", cell):
                if "credit" not in col_map:
                    col_map["credit"] = c_idx
            elif "amount" in cell or re.search(r"\bamt\b", cell):
                if "amount" not in col_map:
                    col_map["amount"] = c_idx
            elif "payment" in cell or "personal" in cell:
                if "payment_type" not in col_map:
                    col_map["payment_type"] = c_idx
            elif "type" in cell:
                if "type" not in col_map:
                    col_map["type"] = c_idx
            elif any(k in cell for k in ("purpose", "description", "narration", "particular", "remarks")):
                if "purpose" not in col_map:
                    col_map["purpose"] = c_idx
            elif "category" in cell:
                if "category" not in col_map:
                    col_map["category"] = c_idx
            elif any(k in cell for k in ("previous balance", "prev balance", "prev. balance", "prev bal", "opening balance", "opening bal", "op bal")):
                if "prev_balance" not in col_map:
                    col_map["prev_balance"] = c_idx
            elif "balance" in cell or re.search(r"\bbal\b", cell):
                if "balance" not in col_map:
                    col_map["balance"] = c_idx
            elif any(k in cell for k in ("ref no", "reference", "utr", "rrn", "txn id", "tran id", "transaction id")):
                if "ref_no" not in col_map:
                    col_map["ref_no"] = c_idx
            elif any(k in cell for k in ("cheque", "chq")):
                if "cheque_no" not in col_map:
                    col_map["cheque_no"] = c_idx

        if value_date_col is not None:
            col_map["value_date"] = value_date_col
        if "date" not in col_map and value_date_col is not None:
            col_map["date"] = value_date_col
        return col_map

    def _process_raw_table(self, rows: List[List[Any]]) -> List[Transaction]:
        """
        Identifies header row, column mapping (Date, Amount / Debit / Credit, Narration/Purpose),
        and extracts valid transactions.
        """
        header_idx = -1
        col_map: Dict[str, int] = {}
        best_score = -1

        # Score candidate header rows within first 80 rows to avoid matching metadata banner lines
        for idx, row in enumerate(rows[:80]):
            normalized = [str(c or "").strip().lower() for c in row]
            cand_map = self._build_col_map(normalized)
            if "date" not in cand_map:
                continue

            has_amount_col = any(k in cand_map for k in ("debit", "credit", "amount"))
            has_desc_col = "purpose" in cand_map
            if not (has_amount_col or has_desc_col):
                continue

            score = len(cand_map) * 2
            if has_amount_col:
                score += 10
            if "balance" in cand_map or "prev_balance" in cand_map:
                score += 4

            # Check whether immediately following rows look like real transaction records
            date_c = cand_map["date"]
            valid_following = 0
            for probe in rows[idx + 1 : idx + 6]:
                if date_c < len(probe) and parse_date_string(probe[date_c]):
                    valid_following += 1
            score += valid_following * 5

            if score > best_score:
                best_score = score
                header_idx = idx
                col_map = cand_map

        if header_idx == -1 or "date" not in col_map:
            # Fallback heuristic: assume col 0 is date, col 1 is amount/type, etc.
            col_map = {"date": 0, "amount": 1, "purpose": 2}
            data_rows = rows
        else:
            data_rows = rows[header_idx + 1 :]

        transactions: List[Transaction] = []

        for row in data_rows:
            if not row:
                continue

            # Extract date
            date_col = col_map.get("date", 0)
            if date_col >= len(row):
                continue
            raw_date = row[date_col]
            parsed_date = parse_date_string(raw_date)
            if not parsed_date:
                continue

            # Extract Value Date (separate from primary Transaction Date) and Reference No
            val_date_col = col_map.get("value_date")
            parsed_value_date = (
                parse_date_string(row[val_date_col])
                if (val_date_col is not None and val_date_col < len(row))
                else None
            )

            ref_col = col_map.get("ref_no")
            chq_col = col_map.get("cheque_no")
            explicit_ref = row[ref_col] if (ref_col is not None and ref_col < len(row)) else None
            cheque_val = row[chq_col] if (chq_col is not None and chq_col < len(row)) else None

            # Extract Purpose / Description (preserve full original text before refinement)
            purpose_col = col_map.get("purpose")
            if purpose_col is not None and purpose_col < len(row) and row[purpose_col]:
                raw_purpose = str(row[purpose_col]).strip()
            else:
                raw_purpose = "Bank Transaction"
            ref_no = extract_reference_number(raw_purpose, explicit_ref=explicit_ref, cheque_no=cheque_val)

            # Extract Amount & Type
            amount = 0.0
            tx_type = "Debit"
            has_explicit_direction = False

            debit_col = col_map.get("debit")
            credit_col = col_map.get("credit")
            amount_col = col_map.get("amount")
            type_col = col_map.get("type")

            if debit_col is not None and credit_col is not None:
                # Separate Debit and Credit columns
                deb_val = self._clean_numeric(row[debit_col] if debit_col < len(row) else None)
                cred_val = self._clean_numeric(row[credit_col] if credit_col < len(row) else None)

                if cred_val is not None and abs(cred_val) > 0:
                    amount = abs(cred_val)
                    tx_type = "Credit"
                    has_explicit_direction = True
                elif deb_val is not None and abs(deb_val) > 0:
                    amount = abs(deb_val)
                    tx_type = "Debit"
                    has_explicit_direction = True
                else:
                    continue
            elif amount_col is not None and amount_col < len(row):
                val = self._clean_numeric(row[amount_col])
                if val is None or val == 0:
                    continue

                if val < 0:
                    amount = abs(val)
                    tx_type = "Debit"
                    has_explicit_direction = True
                else:
                    amount = val
                    if type_col is not None and type_col < len(row) and row[type_col]:
                        t_str = str(row[type_col]).strip().lower()
                        tx_type = (
                            "Credit"
                            if ("cr" in t_str or "credit" in t_str or "dep" in t_str or t_str == "c")
                            else "Debit"
                        )
                        has_explicit_direction = True
                    else:
                        tx_type = "Credit" if "credit" in raw_purpose.lower() or "deposit" in raw_purpose.lower() else "Debit"
            elif debit_col is not None and debit_col < len(row):
                deb_val = self._clean_numeric(row[debit_col])
                if deb_val is None or abs(deb_val) == 0:
                    continue
                amount = abs(deb_val)
                tx_type = "Debit"
                has_explicit_direction = True
            elif credit_col is not None and credit_col < len(row):
                cred_val = self._clean_numeric(row[credit_col])
                if cred_val is None or abs(cred_val) == 0:
                    continue
                amount = abs(cred_val)
                tx_type = "Credit"
                has_explicit_direction = True
            else:
                continue

            if round(amount, 2) <= 0:
                continue

            # Check payment_type / category columns or infer
            pay_col = col_map.get("payment_type")
            cat_col = col_map.get("category")

            inferred_pay, inferred_cat, purpose_refined, inferred_type = guess_category_and_type(
                raw_purpose, default_type=tx_type, default_category=DEFAULT_PAYMENT_TYPE
            )

            if pay_col is not None and pay_col < len(row) and row[pay_col]:
                raw_pay = str(row[pay_col]).strip()
                matched_pay = next((p for p in PAYMENT_TYPES if p.lower() == raw_pay.lower()), None)
                payment_type = matched_pay or DEFAULT_PAYMENT_TYPE
            else:
                payment_type = inferred_pay

            if cat_col is not None and cat_col < len(row) and row[cat_col]:
                raw_cat = str(row[cat_col]).strip()
                if raw_cat in PAYMENT_TYPES and pay_col is None:
                    # Legacy CSV where "Category" meant Personal/Family
                    payment_type = raw_cat
                    category = infer_category_from_text(raw_purpose, tx_type)
                else:
                    matched_cat = next((c for c in TRANSACTION_CATEGORIES if c.lower() == raw_cat.lower()), None)
                    category = matched_cat or raw_cat
            else:
                category = inferred_cat
                raw_purpose = purpose_refined
                if not has_explicit_direction and tx_type != "Credit":
                    tx_type = inferred_type

            # Check optional Previous Balance / Closing Balance columns
            prev_col = col_map.get("prev_balance")
            bal_col = col_map.get("balance")
            prev_val = self._clean_numeric(row[prev_col]) if (prev_col is not None and prev_col < len(row)) else None
            bal_val = self._clean_numeric(row[bal_col]) if (bal_col is not None and bal_col < len(row)) else None

            tx_prev_bal: Optional[float] = None
            tx_net_bal: Optional[float] = None
            rounded_amt = round(amount, 2)
            if prev_val is not None:
                tx_prev_bal = round(prev_val, 2)
                tx_net_bal = (
                    round(bal_val, 2)
                    if bal_val is not None
                    else round(tx_prev_bal + rounded_amt if tx_type == "Credit" else tx_prev_bal - rounded_amt, 2)
                )
            elif bal_val is not None:
                tx_net_bal = round(bal_val, 2)
                tx_prev_bal = round(bal_val - rounded_amt if tx_type == "Credit" else bal_val + rounded_amt, 2)

            tx = Transaction(
                transaction_date=parsed_date,
                amount=rounded_amt,
                transaction_type=tx_type,
                purpose=raw_purpose or "Bank Transaction",
                payment_type=payment_type,
                category=category,
                value_date=parsed_value_date,
                reference_number=ref_no,
                previous_balance=tx_prev_bal,
                net_balance=tx_net_bal,
            )
            transactions.append(tx)

        # Preserve chronological intra-day order for reverse-chronological statements
        if len(transactions) >= 2:
            if transactions[0].transaction_date > transactions[-1].transaction_date:
                transactions.reverse()
            elif transactions[0].transaction_date == transactions[-1].transaction_date:
                t0, t1 = transactions[0], transactions[1]
                is_reverse_chain = (
                    t0.previous_balance is not None
                    and t1.net_balance is not None
                    and round(t0.previous_balance, 2) == round(t1.net_balance, 2)
                    and not (
                        t1.previous_balance is not None
                        and t0.net_balance is not None
                        and round(t1.previous_balance, 2) == round(t0.net_balance, 2)
                    )
                )
                if is_reverse_chain:
                    transactions.reverse()

        # Sort chronologically by date
        transactions.sort(key=lambda x: x.transaction_date)

        # Backfill missing previous_balance from subsequent row when earliest row lacked a Balance cell
        for idx in range(len(transactions) - 2, -1, -1):
            curr_tx = transactions[idx]
            next_tx = transactions[idx + 1]
            if curr_tx.previous_balance is None and next_tx.previous_balance is not None:
                curr_net = round(float(next_tx.previous_balance), 2)
                curr_tx.net_balance = curr_net
                curr_tx.previous_balance = round(
                    curr_net - curr_tx.amount if curr_tx.is_credit else curr_net + curr_tx.amount,
                    2,
                )

        return transactions

    def _clean_numeric(self, val: Any) -> Optional[float]:
        """Convert various currency/number formats into float."""
        if val is None or isinstance(val, bool):
            return None
        if isinstance(val, (int, float)):
            return float(val) if val == val else None  # Reject NaN cleanly

        s = str(val).replace(",", "").strip()
        if not s or s in ("-", "--", "nil", "NIL", "N/A", "na", "NA"):
            return None

        is_paren_negative = s.startswith("(") and s.endswith(")")
        is_dr = bool(re.search(r"\bdr\.?\b", s, flags=re.IGNORECASE))
        cleaned = (
            s.replace("₹", "")
            .replace("$", "")
            .replace("€", "")
            .replace("£", "")
        )
        cleaned = re.sub(r"\b(?:rs\.?|inr|dr\.?|cr\.?)\b", "", cleaned, flags=re.IGNORECASE)
        match = re.search(r"-?\d+(?:\.\d+)?", cleaned)
        if not match:
            return None

        try:
            num = float(match.group(0))
            if is_dr or is_paren_negative:
                return -abs(num)
            return num
        except ValueError:
            return None

    def import_transactions(
        self,
        transactions: List[Transaction],
        skip_duplicates: bool = True,
        update_initial_balance: bool = True,
    ) -> Tuple[int, int]:
        """
        Persists transactions to database with reference-aware and occurrence-safe duplicate
        avoidance using a single atomic batch insert.

        - When a transaction carries a unique bank reference number (UTR / RRN / UPI ref / cheque no),
          duplicates are matched against previously persisted records by (date, ref, amount, type).
          Different references on the same date/amount/description are always preserved.
        - When reference numbers are absent, a multiset counter built strictly from pre-existing
          database records consumes at most one slot per already-stored matching entry, so multiple
          legitimate identical transactions inside the same bank statement are never dropped.
        """
        existing = self.db.get_all_raw_transactions()
        existing_ref_counts: Counter[Tuple[str, str, float, str]] = Counter()
        existing_fallback_counts: Counter[Tuple[str, float, str, str]] = Counter()

        for t in existing:
            t_ref = (t.reference_number or extract_reference_number(t.purpose) or "").strip().lower()
            if t_ref:
                existing_ref_counts[(t.transaction_date, t_ref, round(t.amount, 2), t.transaction_type)] += 1
            else:
                existing_fallback_counts[
                    (t.transaction_date, round(t.amount, 2), t.transaction_type, t.purpose.strip().lower())
                ] += 1

        to_insert: List[Transaction] = []
        skipped = 0

        for tx in transactions:
            tx_ref = (tx.reference_number or extract_reference_number(tx.purpose) or "").strip()
            if not tx.reference_number and tx_ref:
                tx.reference_number = tx_ref

            if skip_duplicates:
                if tx_ref:
                    rkey = (tx.transaction_date, tx_ref.lower(), round(tx.amount, 2), tx.transaction_type)
                    if existing_ref_counts[rkey] > 0:
                        existing_ref_counts[rkey] -= 1
                        skipped += 1
                        continue
                else:
                    fkey = (tx.transaction_date, round(tx.amount, 2), tx.transaction_type, tx.purpose.strip().lower())
                    if existing_fallback_counts[fkey] > 0:
                        existing_fallback_counts[fkey] -= 1
                        skipped += 1
                        continue

            to_insert.append(tx)

        imported = self.db.insert_transactions_bulk(to_insert)

        # Set initial balance from the chronologically first transaction in the imported statement
        if update_initial_balance and transactions:
            first_idx = min(range(len(transactions)), key=lambda i: transactions[i].transaction_date)
            first_tx = transactions[first_idx]
            if first_tx.previous_balance is not None:
                self.db.update_initial_balance(round(float(first_tx.previous_balance), 2))

        return imported, skipped


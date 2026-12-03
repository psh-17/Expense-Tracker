"""
Export service supporting Excel (.xlsx) with formulas and conditional formatting,
CSV, and professional PDF reports using ReportLab.
"""

import csv
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import openpyxl
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape, A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from expense_tracker.models.transaction import AppSettings, Transaction
from expense_tracker.ui.components.formatters import format_currency, format_display_date, format_inr_number


class NumberedCanvas(canvas.Canvas):
    """
    Two-pass canvas to dynamically compute and print total page numbers:
    'Page X of Y' on ReportLab PDF exports.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_number(self, page_count: int):
        self.saveState()
        self.setFont("Helvetica", 9)
        self.setFillColor(colors.HexColor("#64748B"))
        # Landscape A4 width is 841.89 points, height is 595.27 points
        page_w, page_h = self._pagesize
        text = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(page_w - 36, 20, text)
        self.drawString(36, 20, "Personal & Family Expense Tracker — Confidential Financial Ledger")
        self.restoreState()


class ExportService:
    """
    Handles exporting transaction ledgers to Excel, CSV, and PDF formats.
    """

    @staticmethod
    def export_to_csv(filepath: Path, transactions: List[Transaction], initial_balance: float) -> None:
        """
        Export transactions to CSV format with running balances.
        """
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)

        with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            # Metadata
            writer.writerow(["# Personal & Family Expense Tracker Ledger"])
            writer.writerow([f"# Exported At: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
            writer.writerow([f"# Initial Balance: {initial_balance:.2f}"])
            writer.writerow([])
            # Header
            writer.writerow([
                "S.No",
                "Date",
                "Amount (₹)",
                "Credit/Debit",
                "Purpose",
                "Type of Payment",
                "Category",
                "Previous Balance (₹)",
                "Net Balance (₹)",
                "Value Date",
                "Reference No",
            ])
            # Data rows
            for tx in transactions:
                writer.writerow([
                    tx.s_no,
                    tx.transaction_date,
                    f"{tx.amount:.2f}",
                    tx.transaction_type,
                    tx.purpose,
                    tx.payment_type,
                    tx.category,
                    f"{(tx.previous_balance or 0.0):.2f}",
                    f"{(tx.net_balance or 0.0):.2f}",
                    tx.value_date or "",
                    tx.reference_number or "",
                ])

    @staticmethod
    def export_to_excel(
        filepath: Path,
        transactions: List[Transaction],
        settings: AppSettings,
        dashboard_summary: dict,
    ) -> None:
        """
        Export transactions to Excel (.xlsx) with:
        - Python-calculated running balances and summary totals written directly as numeric values
          so all spreadsheet viewers display accurate figures without requiring formula recalculation:
            Row 1: Previous Balance = Initial Balance, Net Balance = Previous + Credit - Debit
            Subsequent rows: Previous Balance = Previous Row Net Balance
        - OpenPyXL conditional formatting (Green for credits, Red for debits, Green/Red for balances).
        - Styled summary KPI cards and preserved ledger layout.
        """
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Expense Ledger"
        ws.views.sheetView[0].showGridLines = True

        # Styles definition
        title_font = Font(name="Calibri", size=16, bold=True, color="1E293B")
        subtitle_font = Font(name="Calibri", size=10, italic=True, color="64748B")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")  # Navy

        kpi_title_font = Font(name="Calibri", size=9, color="475569")
        kpi_val_font = Font(name="Calibri", size=12, bold=True, color="0F172A")
        kpi_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")

        thin_border = Border(
            left=Side(style="thin", color="CBD5E1"),
            right=Side(style="thin", color="CBD5E1"),
            top=Side(style="thin", color="CBD5E1"),
            bottom=Side(style="thin", color="CBD5E1"),
        )
        double_bottom_border = Border(
            left=Side(style="thin", color="CBD5E1"),
            right=Side(style="thin", color="CBD5E1"),
            top=Side(style="thin", color="CBD5E1"),
            bottom=Side(style="double", color="1E293B"),
        )

        currency_fmt = '"₹"#,##0.00;[Red]-"₹"#,##0.00;"₹"0.00'

        # Precompute running balances and totals deterministically in Python
        opening_balance = round(float(settings.initial_balance), 2)
        running_balance = opening_balance
        total_credits = 0.0
        total_debits = 0.0
        computed_rows = []
        for idx, tx in enumerate(transactions, start=1):
            amt = round(float(tx.amount), 2)
            prev_bal = round(running_balance, 2)
            if tx.is_credit:
                net_bal = round(prev_bal + amt, 2)
                total_credits = round(total_credits + amt, 2)
            else:
                net_bal = round(prev_bal - amt, 2)
                total_debits = round(total_debits + amt, 2)
            running_balance = net_bal
            computed_rows.append((idx, tx, amt, prev_bal, net_bal))

        closing_balance = round(running_balance, 2)

        # Row 1: Title
        ws["A1"] = "Personal & Family Expense Tracker"
        ws["A1"].font = title_font
        ws["A2"] = f"Exported: {datetime.now().strftime('%d %b %Y, %I:%M %p')} | Currency: INR (₹)"
        ws["A2"].font = subtitle_font

        # Rows 4-5: Summary Cards (written directly as numeric values)
        ws["A4"] = "Initial Balance"
        ws["A5"] = opening_balance
        ws["B4"] = "Total Credits"
        ws["B5"] = total_credits
        ws["C4"] = "Total Debits"
        ws["C5"] = total_debits
        ws["D4"] = "Current Net Balance"
        ws["D5"] = closing_balance

        for col_letter in ["A", "B", "C", "D"]:
            ws[f"{col_letter}4"].font = kpi_title_font
            ws[f"{col_letter}4"].fill = kpi_fill
            ws[f"{col_letter}4"].alignment = Alignment(horizontal="center", vertical="center")
            ws[f"{col_letter}4"].border = thin_border

            ws[f"{col_letter}5"].font = kpi_val_font
            ws[f"{col_letter}5"].fill = kpi_fill
            ws[f"{col_letter}5"].alignment = Alignment(horizontal="center", vertical="center")
            ws[f"{col_letter}5"].border = thin_border
            ws[f"{col_letter}5"].number_format = currency_fmt

        # Specific KPI color hints
        ws["B5"].font = Font(name="Calibri", size=12, bold=True, color="16A34A")  # Green for credits
        ws["C5"].font = Font(name="Calibri", size=12, bold=True, color="DC2626")  # Red for debits
        ws["D5"].font = Font(name="Calibri", size=13, bold=True, color="1E3A8A")  # Bold blue for net balance

        # Row 7: Table Headers
        headers = [
            "S.No",
            "Date",
            "Amount",
            "Credit / Debit",
            "Purpose",
            "Type of Payment",
            "Category",
            "Previous Balance",
            "Net Balance",
            "Value Date",
            "Reference No",
        ]
        table_start_row = 7
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=table_start_row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = thin_border
        ws.row_dimensions[table_start_row].height = 26

        # Row 8+: Data rows with calculated running balances
        start_row = 8
        for i, (seq_no, tx, amt, prev_bal, net_bal) in enumerate(computed_rows):
            current_r = start_row + i

            c_sno = ws.cell(row=current_r, column=1, value=tx.s_no or seq_no)
            c_date = ws.cell(row=current_r, column=2, value=tx.transaction_date)
            c_amount = ws.cell(row=current_r, column=3, value=amt)
            c_type = ws.cell(row=current_r, column=4, value=tx.transaction_type)
            c_purpose = ws.cell(row=current_r, column=5, value=tx.purpose)
            c_pay = ws.cell(row=current_r, column=6, value=tx.payment_type)
            c_cat = ws.cell(row=current_r, column=7, value=tx.category)
            c_prev = ws.cell(row=current_r, column=8, value=prev_bal)
            c_net = ws.cell(row=current_r, column=9, value=net_bal)
            c_val_date = ws.cell(row=current_r, column=10, value=tx.value_date or tx.transaction_date)
            c_ref = ws.cell(row=current_r, column=11, value=tx.reference_number or "")

            # Alignments & formats
            c_sno.alignment = Alignment(horizontal="center")
            c_date.alignment = Alignment(horizontal="center")
            c_type.alignment = Alignment(horizontal="center")
            c_pay.alignment = Alignment(horizontal="center")
            c_cat.alignment = Alignment(horizontal="center")
            c_purpose.alignment = Alignment(horizontal="left")
            c_val_date.alignment = Alignment(horizontal="center")
            c_ref.alignment = Alignment(horizontal="left")

            c_amount.alignment = Alignment(horizontal="right")
            c_prev.alignment = Alignment(horizontal="right")
            c_net.alignment = Alignment(horizontal="right")

            c_amount.number_format = currency_fmt
            c_prev.number_format = currency_fmt
            c_net.number_format = currency_fmt

            # Row zebra striping base
            fill = PatternFill(
                start_color="F8FAFC" if i % 2 == 1 else "FFFFFF",
                end_color="F8FAFC" if i % 2 == 1 else "FFFFFF",
                fill_type="solid",
            )
            for c in [c_sno, c_date, c_amount, c_type, c_purpose, c_pay, c_cat, c_prev, c_net, c_val_date, c_ref]:
                c.fill = fill
                c.border = thin_border

        # Total summary row at bottom
        if transactions:
            tot_row = start_row + len(transactions)
            ws.cell(row=tot_row, column=1, value="").border = double_bottom_border
            ws.cell(row=tot_row, column=2, value="TOTALS").font = Font(name="Calibri", bold=True)
            ws.cell(row=tot_row, column=2).alignment = Alignment(horizontal="center")
            ws.cell(row=tot_row, column=2).border = double_bottom_border

            tot_amt = ws.cell(
                row=tot_row, column=3, value=round(total_credits + total_debits, 2)
            )
            tot_amt.font = Font(name="Calibri", bold=True)
            tot_amt.number_format = currency_fmt
            tot_amt.border = double_bottom_border

            for c_idx in [4, 5, 6, 7, 8, 10, 11]:
                ws.cell(row=tot_row, column=c_idx, value="").border = double_bottom_border

            final_bal = ws.cell(
                row=tot_row, column=9, value=closing_balance
            )
            final_bal.font = Font(name="Calibri", bold=True, size=11, color="1E3A8A")
            final_bal.number_format = currency_fmt
            final_bal.border = double_bottom_border

            # Conditional formatting rules:
            # 1. Credit column (C) when D == "Credit" -> Green text & light green fill
            # 2. Debit column (C) when D == "Debit" -> Red text & light red fill
            # 3. Net Balance column (I): positive -> green, negative -> red
            green_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
            green_font = Font(color="166534", bold=True)
            red_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
            red_font = Font(color="991B1B", bold=True)

            credit_rule = FormulaRule(
                formula=[f'$D{start_row}="Credit"'],
                font=green_font,
                fill=green_fill,
                stopIfTrue=True,
            )
            debit_rule = FormulaRule(
                formula=[f'$D{start_row}="Debit"'],
                font=red_font,
                fill=red_fill,
                stopIfTrue=True,
            )

            c_range = f"C{start_row}:C{tot_row-1}"
            d_range = f"D{start_row}:D{tot_row-1}"
            ws.conditional_formatting.add(c_range, credit_rule)
            ws.conditional_formatting.add(c_range, debit_rule)
            ws.conditional_formatting.add(d_range, credit_rule)
            ws.conditional_formatting.add(d_range, debit_rule)

            # Net balance conditional formatting (Column I)
            pos_balance_rule = CellIsRule(
                operator="greaterThanOrEqual",
                formula=["0"],
                font=Font(color="166534", bold=True),
            )
            neg_balance_rule = CellIsRule(
                operator="lessThan",
                formula=["0"],
                font=Font(color="991B1B", bold=True),
                fill=red_fill,
            )
            i_range = f"I{start_row}:I{tot_row-1}"
            ws.conditional_formatting.add(i_range, pos_balance_rule)
            ws.conditional_formatting.add(i_range, neg_balance_rule)

        # Set optimal column widths
        col_widths = {
            "A": 8,   # S.No
            "B": 14,  # Date
            "C": 16,  # Amount
            "D": 16,  # Credit/Debit
            "E": 28,  # Purpose
            "F": 22,  # Type of Payment
            "G": 18,  # Category
            "H": 18,  # Previous Balance
            "I": 18,  # Net Balance
            "J": 14,  # Value Date
            "K": 26,  # Reference No
        }
        for col_name, width in col_widths.items():
            ws.column_dimensions[col_name].width = width

        wb.save(str(filepath))

    @staticmethod
    def export_to_pdf(
        filepath: Path,
        transactions: List[Transaction],
        settings: AppSettings,
        dashboard_summary: dict,
    ) -> None:
        """
        Generate a publication-grade PDF report using ReportLab.
        Uses Landscape A4 to cleanly accommodate all 8 columns and summary boxes.
        """
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)

        doc = SimpleDocTemplate(
            str(filepath),
            pagesize=landscape(A4),
            leftMargin=36,
            rightMargin=36,
            topMargin=36,
            bottomMargin=40,
        )

        styles = getSampleStyleSheet()
        normal_style = styles["Normal"]

        title_style = ParagraphStyle(
            "DocTitle",
            parent=normal_style,
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            textColor=colors.HexColor("#0F172A"),
        )
        subtitle_style = ParagraphStyle(
            "DocSubTitle",
            parent=normal_style,
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#64748B"),
        )
        card_lbl_style = ParagraphStyle(
            "CardLabel",
            parent=normal_style,
            fontName="Helvetica",
            fontSize=8,
            leading=10,
            alignment=1,  # Center
            textColor=colors.HexColor("#475569"),
        )
        card_val_style = ParagraphStyle(
            "CardVal",
            parent=normal_style,
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=15,
            alignment=1,  # Center
            textColor=colors.HexColor("#0F172A"),
        )
        th_style = ParagraphStyle(
            "TableHead",
            parent=normal_style,
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            alignment=1,  # Center
            textColor=colors.white,
        )
        td_style = ParagraphStyle(
            "TableData",
            parent=normal_style,
            fontName="Helvetica",
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#1E293B"),
        )
        td_center = ParagraphStyle(
            "TableDataCenter", parent=td_style, alignment=1
        )
        td_right = ParagraphStyle(
            "TableDataRight", parent=td_style, alignment=2
        )
        td_credit = ParagraphStyle(
            "TableCredit",
            parent=td_style,
            fontName="Helvetica-Bold",
            textColor=colors.HexColor("#16A34A"),
            alignment=1,
        )
        td_debit = ParagraphStyle(
            "TableDebit",
            parent=td_style,
            fontName="Helvetica-Bold",
            textColor=colors.HexColor("#DC2626"),
            alignment=1,
        )

        story = []

        # Header Title
        story.append(Paragraph("Personal & Family Expense Tracker", title_style))
        story.append(Spacer(1, 4))
        story.append(
            Paragraph(
                f"Generated on {datetime.now().strftime('%d %B %Y at %I:%M %p')} | All values in Indian Rupees (INR ₹)",
                subtitle_style,
            )
        )
        story.append(Spacer(1, 12))

        # Financial Summary Cards Table (7 Cards)
        init_bal_str = format_currency(dashboard_summary.get("initial_balance", 0))
        credits_str = format_currency(dashboard_summary.get("total_credits", 0))
        debits_str = format_currency(dashboard_summary.get("total_debits", 0))
        net_bal_str = format_currency(dashboard_summary.get("current_net_balance", 0))
        personal_str = format_currency(dashboard_summary.get("total_personal_expenses", 0))
        family_str = format_currency(dashboard_summary.get("total_family_expenses", 0))
        grandparents_str = format_currency(dashboard_summary.get("total_grandparents_expenses", 0))

        summary_data = [
            [
                Paragraph("Initial Balance", card_lbl_style),
                Paragraph("Total Credits", card_lbl_style),
                Paragraph("Total Debits", card_lbl_style),
                Paragraph("Current Net Balance", card_lbl_style),
                Paragraph("Personal", card_lbl_style),
                Paragraph("Family", card_lbl_style),
                Paragraph("Grandparent's", card_lbl_style),
            ],
            [
                Paragraph(f"<b>{init_bal_str}</b>", card_val_style),
                Paragraph(f'<font color="#16A34A"><b>{credits_str}</b></font>', card_val_style),
                Paragraph(f'<font color="#DC2626"><b>{debits_str}</b></font>', card_val_style),
                Paragraph(f'<font color="#1E3A8A"><b>{net_bal_str}</b></font>', card_val_style),
                Paragraph(f"<b>{personal_str}</b>", card_val_style),
                Paragraph(f"<b>{family_str}</b>", card_val_style),
                Paragraph(f"<b>{grandparents_str}</b>", card_val_style),
            ],
        ]

        summary_table = Table(summary_data, colWidths=[109.8] * 7)
        summary_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#E2E8F0")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ])
        )
        story.append(summary_table)
        story.append(Spacer(1, 14))

        # Main Transactions Ledger Table
        table_headers = [
            Paragraph("S.No", th_style),
            Paragraph("Date", th_style),
            Paragraph("Amount", th_style),
            Paragraph("Credit / Debit", th_style),
            Paragraph("Purpose", th_style),
            Paragraph("Type of Payment", th_style),
            Paragraph("Category", th_style),
            Paragraph("Previous Balance", th_style),
            Paragraph("Net Balance", th_style),
        ]

        table_rows = [table_headers]

        for tx in transactions:
            type_para = (
                Paragraph(tx.transaction_type, td_credit)
                if tx.is_credit
                else Paragraph(tx.transaction_type, td_debit)
            )

            # Amount styling
            amt_color = "#16A34A" if tx.is_credit else "#DC2626"
            amt_para = Paragraph(
                f'<font color="{amt_color}"><b>{format_currency(tx.amount)}</b></font>',
                td_right,
            )

            # Net balance styling
            net_bal = tx.net_balance or 0.0
            net_color = "#16A34A" if net_bal >= 0 else "#DC2626"
            net_para = Paragraph(
                f'<font color="{net_color}"><b>{format_currency(net_bal)}</b></font>',
                td_right,
            )

            row = [
                Paragraph(str(tx.s_no), td_center),
                Paragraph(format_display_date(tx.transaction_date), td_center),
                amt_para,
                type_para,
                Paragraph(tx.purpose, td_style),
                Paragraph(tx.payment_type, td_center),
                Paragraph(tx.category, td_center),
                Paragraph(format_currency(tx.previous_balance or 0.0), td_right),
                net_para,
            ]
            table_rows.append(row)

        # Usable width in landscape A4 is 841.89 - 72 = 769.89 points
        # Distribution: [32, 62, 70, 62, 173, 88, 76, 103, 103] = 769
        col_widths = [32, 62, 70, 62, 173, 88, 76, 103, 103]

        ledger_table = Table(table_rows, colWidths=col_widths, repeatRows=1)
        ledger_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ])
        )

        story.append(ledger_table)

        # Build document with NumberedCanvas
        doc.build(story, canvasmaker=NumberedCanvas)


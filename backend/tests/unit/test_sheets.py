"""Unit tests for sheet column layout (S4)."""

from app.services.classification.sheets import SHEET_COLUMNS

FOUR_COLS = ["Fecha", "Remitente", "Destinatario", "Mercancía"]


def test_cs_sheet_has_four_columns_no_tipo_envio():
    assert SHEET_COLUMNS["C.S."] == FOUR_COLS


def test_valencia_and_almacen_have_five_columns():
    assert SHEET_COLUMNS["VALENCIA"] == FOUR_COLS + ["Tipo de envío"]
    assert SHEET_COLUMNS["Almacén"] == FOUR_COLS + ["Tipo de envío"]


def test_all_other_sheets_have_four_columns():
    for hoja, cols in SHEET_COLUMNS.items():
        if hoja in ("VALENCIA", "Almacén"):
            continue
        assert cols == FOUR_COLS, f"{hoja} should have exactly 4 columns"

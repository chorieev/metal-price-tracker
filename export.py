from io import BytesIO
from zoneinfo import ZoneInfo

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from config import TIMEZONE

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(bold=True, color="FFFFFF")

COLUMNS = {
    "name": "Material",
    "price": "Price",
    "currency": "Currency",
    "unit": "Unit",
    "change": "Change",
    "change_pct": "Change, %",
    "fetched_at": "Fetched at",
}


def to_frame(rows):
    df = pd.DataFrame(rows, columns=list(COLUMNS))
    if df.empty:
        return df.rename(columns=COLUMNS)

    for col in ("price", "change", "change_pct"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Excel does not support timezone-aware datetimes, so convert to local time first.
    df["fetched_at"] = (
        pd.to_datetime(df["fetched_at"], utc=True)
        .dt.tz_convert(ZoneInfo(TIMEZONE))
        .dt.tz_localize(None)
    )
    df["unit"] = "per " + df["unit"].astype(str)
    return df.rename(columns=COLUMNS)


def style_sheet(ws, df):
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    formats = {
        "Price": "#,##0.00",
        "Change": "+#,##0.00;-#,##0.00;0.00",
        "Change, %": '+0.00"%";-0.00"%";0.00"%"',
        "Fetched at": "yyyy-mm-dd hh:mm",
    }
    for idx, column in enumerate(df.columns, start=1):
        letter = get_column_letter(idx)
        fmt = formats.get(column)
        if fmt:
            for cell in ws[letter][1:]:
                cell.number_format = fmt
        longest = max([len(str(column))] + [len(str(v)) for v in df[column].tolist()])
        ws.column_dimensions[letter].width = min(max(longest + 4, 12), 40)


def build_workbook(latest_rows, history_rows):
    latest = to_frame(latest_rows)
    history = to_frame(history_rows)

    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        sheets = {"Latest": latest, "History": history}
        if not history.empty:
            for material, part in history.groupby("Material"):
                sheets[material[:31]] = part

        for sheet_name, df in sheets.items():
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            style_sheet(writer.sheets[sheet_name], df)

    buffer.seek(0)
    return buffer

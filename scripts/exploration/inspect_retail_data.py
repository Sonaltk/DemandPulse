from openpyxl import load_workbook

file_path = "data/raw/online_retail_II.xlsx"

print("Opening workbook...")

workbook = load_workbook(
    filename=file_path,
    read_only=True,
    data_only=True
)

print("\nSHEETS:", workbook.sheetnames)

for sheet in workbook.worksheets:
    print("\n" + "=" * 65)
    print("SHEET:", sheet.title)
    print("ROWS:", sheet.max_row)
    print("COLUMNS:", sheet.max_column)

    rows = sheet.iter_rows(
        min_row=1,
        max_row=6,
        values_only=True
    )

    for index, row in enumerate(rows):
        print(f"Row {index + 1}: {row}")

workbook.close()

from openpyxl import load_workbook
from collections import Counter

FILE_PATH = "data/raw/online_retail_II.xlsx"

workbook = load_workbook(
    FILE_PATH,
    read_only=True,
    data_only=True
)

counter = Counter()
total_rows = 0

for sheet in workbook.worksheets:
    print("Checking:", sheet.title)

    for row in sheet.iter_rows(min_row=2, values_only=True):
        # Check duplicate business-record combinations.
        key = tuple(row)

        counter[key] += 1
        total_rows += 1

workbook.close()

duplicate_groups = sum(
    1 for count in counter.values() if count > 1
)

duplicate_extra_rows = sum(
    count - 1 for count in counter.values() if count > 1
)

print("\nTotal records:", total_rows)
print("Unique record combinations:", len(counter))
print("Duplicate groups:", duplicate_groups)
print("Duplicate extra rows:", duplicate_extra_rows)
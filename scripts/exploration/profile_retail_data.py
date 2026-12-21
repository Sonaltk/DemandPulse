
from openpyxl import load_workbook
from collections import defaultdict

FILE_PATH = "data/raw/online_retail_II.xlsx"

workbook = load_workbook(
    FILE_PATH,
    read_only=True,
    data_only=True
)

stats = defaultdict(int)
missing = defaultdict(int)

countries = set()
products = set()

min_date = None
max_date = None

columns = [
    "Invoice",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "Price",
    "Customer ID",
    "Country"
]

print("Starting full dataset profiling...\n")

for sheet in workbook.worksheets:

    print(f"Processing: {sheet.title}")

    for row in sheet.iter_rows(
        min_row=2,
        values_only=True
    ):

        stats["total_rows"] += 1

        record = dict(zip(columns, row))

        # Missing value counts
        for column, value in record.items():
            if value is None:
                missing[column] += 1

        invoice = record["Invoice"]
        product = record["StockCode"]
        quantity = record["Quantity"]
        price = record["Price"]
        date = record["InvoiceDate"]
        country = record["Country"]

        # Cancellation invoices
        if invoice is not None:
            if str(invoice).strip().upper().startswith("C"):
                stats["cancellation_invoices"] += 1

        # Quantity checks
        if isinstance(quantity, (int, float)):
            if quantity < 0:
                stats["negative_quantity_rows"] += 1
            elif quantity == 0:
                stats["zero_quantity_rows"] += 1

        # Price checks
        if isinstance(price, (int, float)):
            if price < 0:
                stats["negative_price_rows"] += 1
            elif price == 0:
                stats["zero_price_rows"] += 1

        # Unique products and countries
        if product is not None:
            products.add(str(product).strip())

        if country is not None:
            countries.add(str(country).strip())

        # Date range
        if date is not None:
            if min_date is None or date < min_date:
                min_date = date

            if max_date is None or date > max_date:
                max_date = date

workbook.close()

print("\n" + "=" * 55)
print("DATASET PROFILING RESULTS")
print("=" * 55)

print("\nTotal records:", stats["total_rows"])

print("\nMissing values:")
for column in columns:
    print(f"{column}: {missing[column]}")

print("\nData quality:")
for key, value in stats.items():
    if key != "total_rows":
        print(f"{key}: {value}")

print("\nUnique countries:", len(countries))
print("Unique products:", len(products))

print("\nDate range:")
print("Start:", min_date)
print("End:", max_date)

print("\nProfiling completed.")

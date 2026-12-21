import pandas as pd

df = pd.read_parquet("data/raw/online_retail_II.parquet")

print("Date range:", df["InvoiceDate"].min(), "to", df["InvoiceDate"].max())
print("Unique products:", df["StockCode"].nunique())
print("Unique countries:", df["Country"].nunique())

print("\nMissing values per column:")
print(df.isna().sum())

print("\nCancellation invoices (start with C):",
      df["Invoice"].str.startswith("C", na=False).sum())
print("Quantity <= 0:", (df["Quantity"] <= 0).sum())
print("Price <= 0:", (df["Price"] <= 0).sum())
print("Exact duplicate rows:", df.duplicated().sum())

# Real products have codes starting with 5 digits, like 85123A. Others (POST, M, D...) are not products.
non_product = ~df["StockCode"].str.match(r"^\d{5}", na=False)
print("\nNon-product stock codes:", non_product.sum())
print(df.loc[non_product, "StockCode"].value_counts().head(10))

print("\nRows by country (top 5):")
print(df["Country"].value_counts().head(5))
import pandas as pd

path = "data/raw/online_retail_II.xlsx"
sheets = pd.read_excel(path, sheet_name=None)
df = pd.concat(sheets.values(), ignore_index=True)

# Any column holding text (or a mix of text and numbers) becomes a proper string column.
# Missing values stay missing.
for col in df.select_dtypes(include="object").columns:
    df[col] = df[col].astype("string")

# Customer ID is float because of missing values; make it a whole number that allows blanks
df["Customer ID"] = df["Customer ID"].astype("Int64")

df.to_parquet("data/raw/online_retail_II.parquet", index=False)
print(df.shape)
print(df.dtypes)
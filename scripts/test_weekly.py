from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from src.processing.clean_retail import clean_retail
from src.processing.weekly_demand import weekly_demand

spark = SparkSession.builder.master("local[*]").appName("weekly-test").getOrCreate()
spark.sparkContext.setLogLevel("ERROR")

clean, _ = clean_retail(spark.read.parquet("data/raw/online_retail_II.parquet"))
weekly = weekly_demand(clean).cache()

total = weekly.count()
zeros = weekly.filter(F.col("units") == 0).count()

print("rows:", total)
print("SKUs:", weekly.select("stock_code").distinct().count())
print("weeks:", weekly.select("week_start").distinct().count())
print("first week:", weekly.agg(F.min("week_start")).first()[0])
print("last week:", weekly.agg(F.max("week_start")).first()[0])
print(f"share of zero-demand rows: {zeros / total:.1%}")

weekly.orderBy("stock_code", "week_start").show(10)

weekly.write.mode("overwrite").parquet("data/processed/weekly_demand")
spark.stop()
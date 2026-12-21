from pyspark.sql import SparkSession
from src.processing.clean_retail import clean_retail

spark = SparkSession.builder.master("local[*]").appName("clean-test").getOrCreate()

df = spark.read.parquet("data/raw/online_retail_II.parquet")
clean, report = clean_retail(df)

for key, value in report.items():
    print(f"{key:30s}{value:>10,}")

clean.printSchema()
spark.stop()
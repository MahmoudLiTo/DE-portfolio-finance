from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = SparkSession.builder.appName("smoke-minio").getOrCreate()

df = spark.range(0, 10).withColumn("ts", F.current_timestamp())

path = "s3a://silver/smoke_minio/date=2026-02-28/"
df.write.mode("overwrite").parquet(path)

df2 = spark.read.parquet(path)
print("Read back count:", df2.count())
df2.show(truncate=False)

spark.stop()
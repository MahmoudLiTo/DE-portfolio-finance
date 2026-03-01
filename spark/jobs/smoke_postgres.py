from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = SparkSession.builder.appName("smoke-postgres").getOrCreate()

df = spark.range(0, 5).withColumn("loaded_at", F.current_timestamp())

jdbc_url = f"jdbc:postgresql://postgres:5432/{spark.conf.get('spark.postgres.db', 'analytics')}"
props = {
    "user": spark.conf.get("spark.postgres.user", "analytics_user"),
    "password": spark.conf.get("spark.postgres.password", "analytics_pass"),
    "driver": "org.postgresql.Driver",
}

table = "public.smoke_spark_write"
df.write.mode("overwrite").jdbc(jdbc_url, table, properties=props)

df2 = spark.read.jdbc(jdbc_url, table, properties=props)
print("Read back count:", df2.count())
df2.show(truncate=False)

spark.stop()
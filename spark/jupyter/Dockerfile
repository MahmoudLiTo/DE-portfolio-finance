FROM apache/spark:3.4.3 AS spark-dist

FROM jupyter/base-notebook:python-3.11

USER root

RUN apt-get update \
    && apt-get install -y --no-install-recommends openjdk-17-jre-headless \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

COPY --from=spark-dist /opt/spark /opt/spark
COPY requirements.txt /tmp/requirements.txt

RUN ln -sf /opt/spark/python/lib/py4j-*-src.zip /opt/spark/python/lib/py4j-src.zip

RUN pip install --no-cache-dir \
    -r /tmp/requirements.txt \
    pandas \
    pyarrow \
    && rm -f /tmp/requirements.txt

ENV SPARK_HOME=/opt/spark
ENV JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
ENV PYTHONPATH="/opt/spark/python:/opt/spark/python/lib/py4j-src.zip"
ENV PATH="${SPARK_HOME}/bin:${JAVA_HOME}/bin:${PATH}"

USER ${NB_UID}

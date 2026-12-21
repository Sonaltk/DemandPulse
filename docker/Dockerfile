
FROM apache/airflow:3.3.1

USER root

# Install Java 17
# RUN apt-get update && \
#     apt-get install -y --no-install-recommends \
#   
#     openjdk-17-jre-headless && \
#     apt-get clean && \
#     rm -rf /var/lib/apt/lists/* && \
#     JAVA_PATH="$(dirname "$(dirname "$(readlink -f "$(command -v java)")")")" && \
#     ln -sfn "$JAVA_PATH" /usr/lib/jvm/default-java
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    openjdk-17-jre-headless libgomp1 && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/* && \
    JAVA_PATH="$(dirname "$(dirname "$(readlink -f "$(command -v java)")")")" && \
    ln -sfn "$JAVA_PATH" /usr/lib/jvm/default-java

# Set Java environment
ENV JAVA_HOME=/usr/lib/jvm/default-java
ENV PATH="${JAVA_HOME}/bin:${PATH}"

USER airflow

# Install Python dependencies
COPY requirements.txt /requirements.txt

RUN pip install --no-cache-dir -r /requirements.txt

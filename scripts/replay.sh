#!/bin/bash
# Re-run the pipeline as if it were each Sunday, using only the data available then.
for d in 2011-09-04 2011-09-11 2011-09-18 2011-09-25 \
         2011-10-02 2011-10-09 2011-10-16 2011-10-23 2011-10-30 \
         2011-11-06 2011-11-13 2011-11-20 2011-11-27; do
  docker compose exec -T airflow-scheduler airflow dags trigger \
    demandpulse_forecast_pipeline --conf "{\"as_of\": \"$d\"}" > /dev/null
  echo "queued replay as_of=$d"
done
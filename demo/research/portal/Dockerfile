FROM portal-research-demo-base
COPY . /tmp/demo-plugins
RUN pip install --no-cache-dir --no-deps --target /demo-plugins /tmp/demo-plugins
# First on the path, so the GCP tile exists before BigQuery adds itself to it.
ENV PYTHONPATH=/demo-plugins

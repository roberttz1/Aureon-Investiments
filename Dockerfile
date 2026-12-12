FROM python:3.12-slim
WORKDIR /app
COPY server.py market.py index.html ./
RUN mkdir /app/data && chown -R 10001:10001 /app
USER 10001:10001
ENV BIND=0.0.0.0 PORT=8000 DATA_FILE=/app/data/state.json
EXPOSE 8000
CMD ["python","server.py"]

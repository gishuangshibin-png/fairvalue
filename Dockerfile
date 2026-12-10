FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV DATA_DIR=/app/data PORT=8501
VOLUME /app/data
CMD ["sh", "start.sh"]

FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ .

EXPOSE 8501

ENV PYTHONPATH=/app

RUN useradd -m appuser
USER appuser

CMD ["python", "-m", "streamlit", "run", "chatbot/app.py", \
     "--server.port=8501", \
     "--server.address=0.0.0.0"]

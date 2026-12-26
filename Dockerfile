FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DB_PATH=/data/twiggy.sqlite PORT=8000 LLM_URL=""
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -u 10001 --create-home twiggy && mkdir /data && chown twiggy /data
COPY agent.py accounts.py contract.py main.py planner.py genie.py multilingual.py whatsapp_channel.py dishes.json restaurants.json index.html whatsapp.html ./
COPY static ./static
USER twiggy
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/health',timeout=3)"
CMD ["sh","-c","exec python -m uvicorn main:app --host 0.0.0.0 --port $PORT --workers 1"]

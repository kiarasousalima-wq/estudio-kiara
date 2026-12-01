FROM python:3.12-slim
WORKDIR /app
COPY kiara3/ kiara3/
COPY tests/ tests/
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py feed.py federal.py archive.py ./
RUN python -m unittest discover -s tests -v
USER 65534
EXPOSE 8080
CMD ["python","server.py"]

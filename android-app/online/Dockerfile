FROM python:3.12-slim
WORKDIR /app
COPY kiara3/ kiara3/
COPY tests/ tests/
COPY server.py feed.py federal.py ./
RUN python -m unittest discover -s tests -v
USER 65534
EXPOSE 8080
CMD ["python","server.py"]

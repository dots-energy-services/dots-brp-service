FROM python:3.13

RUN mkdir /app/
WORKDIR /app
ENV PYTHONPATH=/app/src

COPY src/Brpcalculationservice src/Brpcalculationservice
COPY src/model src/model
COPY pyproject.toml ./
COPY README.md ./
COPY requirements.txt ./
RUN pip install -r requirements.txt
RUN pip install ./

# ENTRYPOINT python3 src/Brpcalculationservice/brpcalculationservice.py
ENTRYPOINT ["python3", "src/Brpcalculationservice/brpcalculationservice.py"]
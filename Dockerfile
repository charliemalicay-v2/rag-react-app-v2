FROM python:3.14-slim

WORKDIR /app

COPY Pipfile Pipfile.lock ./

RUN pip install pipenv && pipenv install --system --deploy

COPY . .

CMD uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT

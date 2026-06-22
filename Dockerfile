FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /code

# Copia os metadados e o pacote ANTES de instalar: o build (packages=["app"])
# precisa do diretório app/ presente. Mantém o cache da camada de dependências
# enquanto pyproject.toml e app/ não mudam.
COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir .

# Copia o restante do projeto (alembic, testes, etc.)
COPY . .

# API por padrão; o serviço worker sobrescreve o command no compose
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

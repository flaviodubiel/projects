# IA Pipeline: ChatGPT → Claude

Servidor FastAPI: o ChatGPT gera um rascunho a partir do `prompt` e o Claude revisa e devolve a versão final.

```
ia-pipeline/
├── app/
│   ├── __init__.py
│   └── main.py          # endpoints /health e /processar
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Rodar localmente

```bash
cd ia-pipeline
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # preencha as duas chaves
uvicorn app.main:app --reload --port 8000
```

## Testar

```bash
curl -X POST http://localhost:8000/processar \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Escreva uma função Python que valide um CPF."}'
```

Documentação interativa (Swagger): http://localhost:8000/docs

## Erros

| Código | Causa |
| --- | --- |
| 422 | `prompt` ausente/vazio, ou o Claude recusou o conteúdo |
| 429 | Limite de uso/créditos de uma das APIs |
| 500 | Chave não definida no `.env` |
| 502 | Chave inválida ou erro devolvido pela API |
| 503 | Falha de conexão |

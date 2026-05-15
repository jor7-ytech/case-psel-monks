# Política de Segurança

## Autenticação

Este projeto usa exclusivamente o Google Application Default Credentials (ADC).
Nenhuma chave de API está armazenada no código-fonte.

Para autenticar:

```bash
gcloud auth application-default login
```
## Escopo

- SQL injection: todas as queries usam `ScalarQueryParameter` do BigQuery, nunca concatenacao de string
- Prompt injection: validacao de escopo do input ocorre antes de qualquer chamada ao LLM
- Secrets: nenhuma credencial no codigo; `.env` esta no `.gitignore`; `.env.example` contem apenas placeholders

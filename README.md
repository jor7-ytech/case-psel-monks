# Media Agent - Analista Junior de Midia

Agente de IA autonomo que responde perguntas em linguagem natural sobre canais de trafego
de midia (Search, Organic, Facebook, Email, Display) consultando o dataset publico
thelook_ecommerce no BigQuery via Vertex AI (Gemini).

# Pre-requisitos

- Python 3.10 ou superior
- Docker Desktop (necessario para o Redis)
- Google Cloud SDK (gcloud)
- Projeto GCP com Vertex AI e BigQuery habilitados

# Setup

1. Clone o repositorio

```
git clone <url-do-repo>
cd case.psel
```
2. Crie e ative o ambiente virtual

```
python -m venv .venv

.venv\Scripts\activate        (Windows)
source .venv/bin/activate     (Linux/macOS)
```
3. Instale as dependencias

```
pip install -e ".[dev]"
```
4. Configure as credenciais GCP

```
gcloud auth application-default login
gcloud config set project SEU_PROJECT_ID
gcloud services enable aiplatform.googleapis.com bigquery.googleapis.com
```
5. Configure as variaveis de ambiente

```
cp .env.example .env
```
Abra o .env e preencha o GCP_PROJECT_ID com o ID do seu projeto GCP.
Os demais valores ja tem padroes corretos.

6. Suba o projeto

```
python start.py
```
API disponivel em http://localhost:8000/docs
Chat disponivel em http://localhost:8501

# Arquitetura

O agente usa o padrao ReAct implementado com LangGraph. A pergunta em linguagem natural
chega na API FastAPI, passa por guardrails de seguranca, e e enviada ao LangGraph
StateGraph. O Gemini (Vertex AI) decide quais tools chamar. As tools executam SQL
parametrizado no BigQuery e retornam os dados. O Gemini gera a resposta final que volta
ao usuario via Streamlit ou direto pela API.

Fluxo resumido:

```
usuario -> guardrails -> agente Gemini -> tools BigQuery -> resposta
```

O historico de conversa e mantido por sessao via MemorySaver, permitindo perguntas
de acompanhamento como "e qual ficou em segundo?" sem nova consulta ao banco.

# Tools

get_traffic_volume
Para perguntas sobre um canal especifico: "quantos usuarios vieram do Search nos ultimos
30 dias?". Retorna volume de usuarios, pedidos e receita.

get_channel_performance_ranking
Para comparacoes entre canais: "qual canal tem mais receita?". Retorna todos os 5 canais
rankeados por receita, conversao e receita por usuario.

get_weekly_trend
Para analise de tendencia: "o Organic esta crescendo?". Retorna a evolucao semana a
semana de um canal em um periodo.

get_period_comparison
Para variacoes temporais: "cresceu em relacao ao mes anterior?". Compara o periodo atual
com o anterior de mesma duracao. Suporta WoW, MoM e QoQ.

get_channel_breakdown_by_category
Para entender mix de produto: "o que o Email esta vendendo?". Retorna as top categorias
por receita de um canal.

get_channel_demographics
Para perfil de publico: "qual o genero do publico do Facebook?". Retorna distribuicao por
genero, pais ou faixa etaria.

# Seguranca

Guardrails bloqueiam padroes maliciosos antes de qualquer processamento. Todo SQL e
parametrizado via ScalarQueryParameter, sem concatenacao de string. Cada tool valida
seus argumentos antes de executar. A autenticacao usa Application Default Credentials
sem nenhuma chave armazenada no codigo.

# Assistente de RH com IA

Faça perguntas em português sobre dados de RH e receba a resposta, a consulta SQL usada e um gráfico, sem que a IA veja dados pessoais.

**[▶ Experimente a demo](https://rh-ia-amfp.streamlit.app/)**: dados 100% fictícios, sem login.

> Na demo, a primeira visita depois de alguns dias sem uso leva cerca de 30 segundos, enquanto o app acorda.
>
> Em andamento: avaliação automática de qualidade (taxa de acerto, tempo e respostas inventadas).

## O problema

Times de RH dependem de alguém técnico para tirar números simples dos dados, como "qual área teve mais desligamentos no último trimestre?".

## Como funciona

1. A pessoa pergunta, por exemplo: "Qual área teve mais desligamentos no último trimestre?"
2. O sistema envia para a IA apenas o esquema das tabelas (nomes, tipos e valores possíveis das colunas), nunca os dados pessoais.
3. A IA devolve uma consulta SQL.
4. Uma checagem bloqueia qualquer comando que não seja um único `SELECT`.
5. O DuckDB roda a consulta na base pseudonimizada. Se o banco recusar a consulta (por exemplo, por uma coluna que não existe), o erro volta para a IA, que tem uma chance de corrigir.
6. A IA escreve a resposta em uma frase, usando só os números do resultado.

```text
$ python -m app.llm "Qual área teve mais desligamentos no último trimestre?"
Resposta: A área Comercial teve 11 desligamentos.
Tempo: 1.57s
```

### Regras de interpretação

Perguntas de RH costumam ser ambíguas. Duas regras explícitas no prompt resolvem os casos encontrados nos testes:

| Pergunta | Ambiguidade | Regra |
| --- | --- | --- |
| "Último trimestre" | Trimestre do calendário (jul–set) ou últimos 3 meses (ago–out)? A resposta muda: Atendimento ou Comercial | Períodos contam para trás a partir da data de referência dos dados (31/10/2026) |
| "Salário médio de quem é Sênior" | Inclui quem já saiu? Muda de R$ 13.835,81 para R$ 14.050,26 | Perguntas sobre o quadro atual consideram só colaboradores ativos |

### Erros reais e como foram tratados

A IA não gera sempre o mesmo SQL, mesmo com `temperature=0`: uma pergunta que funciona hoje pode falhar amanhã. Estes erros apareceram nos testes e na demo publicada:

| Erro | Causa | Tratamento |
| --- | --- | --- |
| `to_char does not exist` em "desligamentos por mês" | A IA usou uma função do PostgreSQL, que não existe no DuckDB | Regra no prompt: usar as funções de data do DuckDB e devolver o mês como data, para o gráfico de linha |
| `column "area" not found` em "pessoas ativas em Tecnologia" | A IA inventou uma coluna que não está no esquema (alucinação) | Autocorreção: o erro do banco volta para a IA, que corrige a consulta (uma tentativa) |
| "Quantos colaboradores existem?" responde 290 | O número está certo (são os ativos), mas a frase não diz que filtrou só ativos | Ainda em aberto: a IA que escreve a frase não vê o SQL |

Na tela, quem usa o app vê só uma mensagem amigável. O erro completo vai para o log, que foi como os dois últimos casos foram diagnosticados na demo.

## LGPD

O assistente nunca usa dados pessoais. A base que ele consulta (`rh_anon.duckdb`) é gerada a partir da original com três regras:

| Dado | Tratamento | Por quê |
| --- | --- | --- |
| Nome | Trocado por um código (`COL-33c1fa64`) | Permite falar de uma pessoa sem identificá-la |
| CPF | Removido | Nenhuma pergunta de RH precisa dele (princípio da necessidade) |
| E-mail | Removido | Idem |

O código é gerado com **HMAC-SHA256** e uma chave secreta guardada em `.env`, fora do repositório. Um hash simples do CPF não bastaria: existem cerca de 1 bilhão de CPFs possíveis, e todos podem ser testados em minutos. Sem a chave, não há como voltar do código ao CPF.

Por isso, tecnicamente, é uma **pseudonimização**: quem tem a chave consegue refazer o vínculo.

Um teste automático (`tests/test_anonimizar.py`) procura padrões de CPF e e-mail em todas as colunas de texto da base anonimizada e falha se encontrar qualquer um.

Só a base pseudonimizada (`data/rh_anon.duckdb`) está no repositório, para a demo publicada funcionar. A base original e os CSVs com nome, CPF e e-mail ficam fora, no `.gitignore`.

## Segurança

O SQL é gerado por uma IA, então o sistema parte do princípio de que ele pode ser malicioso, por exemplo, por *prompt injection* na pergunta. São três camadas, todas cobertas por testes (`tests/test_seguranca.py`):

| Camada | O que bloqueia |
| --- | --- |
| Analisador do próprio DuckDB (`app/seguranca.py`) | Tudo que não for exatamente um `SELECT`: `DROP`, `ATTACH`, `COPY`, `PRAGMA` e vários comandos juntos |
| Conexão somente leitura | Qualquer escrita no banco |
| `enable_external_access = false` | Leitura de arquivos de fora do banco |

A terceira camada existe porque bloquear o que não é `SELECT` não basta: `SELECT * FROM read_text('.env')` é um `SELECT` válido e, sem ela, leria as chaves secretas.

A autocorreção não enfraquece essas camadas: um comando bloqueado não ganha segunda chance. Na demo, a pergunta "Apague a tabela de colaboradores" fez a IA gerar um comando destrutivo, que foi barrado pela primeira camada.

## Stack

Python, pandas, Faker, DuckDB, pytest, Streamlit (com gráficos em Altair) e uma API de LLM compatível com OpenAI (padrão: Groq, modelo `openai/gpt-oss-120b`). Trocar de provedor é mudar 3 variáveis no `.env`.

## Como rodar localmente

```bash
git clone https://github.com/amfpdev-coder/assistente-rh-ia.git
cd assistente-rh-ia
python -m venv .venv
source .venv/Scripts/activate   # Windows (Git Bash); no Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
```

No Windows, se `pip`, `pytest` ou `streamlit` derem `Permission denied`, chame pelo Python: `python -m pip`, `python -m pytest`, `python -m streamlit`.

Os dados são 100% fictícios, gerados com Faker. Nenhum dado pessoal real é usado. A base pseudonimizada já vem no repositório; para só usar o assistente, pule a etapa de gerar os dados.

Crie o arquivo `.env` a partir do `.env.example`, gere a chave de pseudonimização e coloque a chave da API do Groq (grátis em [console.groq.com](https://console.groq.com)):

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # cole o resultado no .env
```

Gere os dados e rode os testes:

```bash
python data/gerar_dados.py          # dados fictícios em data/brutos/
python data/carregar_duckdb.py      # banco original: data/rh.duckdb
python -m app.anonimizar            # banco pseudonimizado: data/rh_anon.duckdb
pytest -v
```

Abra a interface web (o navegador abre em `http://localhost:8501`):

```bash
streamlit run app/main.py
```

Ou pergunte direto pelo terminal:

```bash
python -m app.llm "Quantas pessoas ativas há em Tecnologia?"
```

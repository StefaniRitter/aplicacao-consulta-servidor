# Consulta de Pessoas - Full Stack

Aplicação Full Stack desenvolvida para consulta de servidores públicos ativos e aposentados
por nome, cargo, UF e órgão, com busca exata ou por similaridade.

## Aplicação publicada

A aplicação está publicada no **Render**, com o banco de dados PostgreSQL hospedado no **Neon**.

| Serviço  | Endereço                       |
| -------- | ------------------------------ |
| Frontend | `<URL do frontend no Render>`  |
| API      | `<URL do backend no Render>`   |

No plano gratuito do Render, os serviços "dormem" após 15 minutos sem acesso. A primeira requisição depois disso pode levar cerca de 1 minuto para ser respondida.

## Arquitetura

```
Navegador ──► Frontend (Render) ──► API (Render) ──► PostgreSQL (Neon)
              Flutter Web + Nginx    Flask + Gunicorn
```

| Componente | Tecnologia                 | Hospedagem                    |
| ---------- | -------------------------- | ----------------------------- |
| Banco      | PostgreSQL                 | Neon (região AWS US East 1)   |
| Backend    | Flask executado com Gunicorn | Render, Web Service (Docker) |
| Frontend   | Flutter Web servido por Nginx | Render, Web Service (Docker) |

## Estrutura do projeto

```
aplicacao-servidor-consulta/
├── backend/
│   ├── routes/                     # armazena os endpoints
│   │   ├── health.py               # endpoint de verificação da API e conexão com o banco
│   │   └── api.py                  # endpoint de busca de servidores
│   ├── tests/                      # testes automatizados
│   ├── db.py                       # centraliza a conexão com o PostgreSQL
│   ├── limitador.py                # limita a quantidade de buscas simultâneas
│   ├── server.py                   # inicializa o servidor Flask
│   └── Dockerfile                  # imagem do backend com Gunicorn
│
├── db/
│   ├── raw_data/                   # dados brutos baixados (não versionados)
│   ├── clean_data/                 # dados limpos gerados pelo preparar_dados.py (não versionados)
│   ├── preparar_dados.py           # prepara e limpa os dados
│   ├── importar_dados.py           # importa os dados limpos para o banco
│   └── init.sql                    # SQL de inicialização e estruturação do banco
│
├── frontend/
│   ├── lib/                        # código-fonte Dart
│   ├── pubspec.yaml
│   ├── nginx.conf                  # configuração do servidor web do frontend
│   └── Dockerfile                  # imagem do frontend (build Flutter Web + Nginx)
│
├── .env                            # string de conexão local (não versionado)
├── .dockerignore
├── .gitignore
├── requirements.txt
└── README.md
```

## Variáveis de ambiente

Nenhuma credencial fica no repositório. A string de conexão com o banco é lida da variável de ambiente `DATABASE_URL`: localmente, ela fica no arquivo `.env`, que está no `.gitignore` e no `.dockerignore`; no Render, ela é cadastrada no painel do serviço.

| Variável                 | Onde é usada                            | Descrição                                                                                   |
| ------------------------ | --------------------------------------- | ------------------------------------------------------------------------------------------- |
| `DATABASE_URL`           | Backend e `db/importar_dados.py`        | String de conexão do PostgreSQL, no formato fornecido pelo Neon                              |
| `MAX_BUSCAS_SIMULTANEAS` | Backend (opcional)                      | Limite de buscas simultâneas por worker. Padrão: o dobro da quantidade de núcleos do processador |
| `API_BASE_URL`           | Build do frontend                       | Endereço da API usado pelo site. Padrão: `http://localhost:3000`                             |
| `API_TIMEOUT_SEGUNDOS`   | Build do frontend (opcional)            | Tempo máximo de espera das buscas. Padrão: `90` no Dockerfile e `10` no `flutter run`        |
| `PORT`                   | Render                                  | Porta em que o contêiner escuta: `3000` no backend e `80` no frontend                         |

## Execução

Siga os passos abaixo para configurar o banco, importar os dados e publicar a aplicação.

### 1. Criar o banco no Neon

1. Crie um projeto no [Neon](https://neon.tech). O banco `neondb` é criado automaticamente.
2. No **SQL Editor** do Neon, execute o conteúdo de `db/init.sql`.

O script ativa as extensões `unaccent` e `pg_trgm`, cria as tabelas `cargos` (servidores ativos) e `aposentados`, a view `servidores_busca`, que junta as duas tabelas, e os índices de busca. Ele pode ser executado mais de uma vez sem erro.

### 2. Configurar as variáveis de ambiente

Na raiz do projeto, crie o arquivo `.env` com a string de conexão copiada da opção **Connect** do painel do Neon:

```dotenv
DATABASE_URL=postgresql://<usuario>:<senha>@<endpoint>.us-east-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require
```

O Neon oferece a conexão direta e a conexão com pooler (o endereço termina em `-pooler`). A conexão direta é a indicada para a importação dos dados. A conexão com pooler é a indicada para a API, que abre uma conexão nova a cada requisição.

### 3. Instalar as dependências

Na raiz do projeto, crie e ative um ambiente virtual e instale as dependências. O `pandas` é usado apenas pelos scripts de dados, por isso não está no `requirements.txt` do backend.

No Windows (PowerShell):

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt pandas
```

No Linux ou macOS:

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt pandas
```

### 4. Preparar os dados

Coloque os arquivos brutos do Portal da Transparência na pasta `db/raw_data/`:

```
db/raw_data/APOSENTADOS_052026_FULL.csv
db/raw_data/CARREIRA_082026.txt
```

Na raiz do projeto, execute:

```
python db/preparar_dados.py
```

O script gera `db/clean_data/aposentados_limpos.csv` e `db/clean_data/cargos_limpos.csv`, além de um `log.txt` com o resumo dos dados. Durante a limpeza, ele:

- corrige as linhas em que o texto da portaria de aposentadoria contém `;`, o mesmo caractere que separa as colunas;
- corrige símbolos gravados com a codificação errada (`Ì` vira `º` e `Ý` vira `§`);
- converte datas e valores para os tipos usados no banco.

Se o arquivo bruto de cargos não estiver em `raw_data/`, o `cargos_limpos.csv` já existente é mantido.

### 5. Importar os dados

Na raiz do projeto, execute:

```
python db/importar_dados.py
```

O script lê a `DATABASE_URL` do `.env`, verifica se as tabelas existem e estão vazias, e envia os dados com o comando `COPY` do PostgreSQL. Toda a carga acontece numa única transação: se algo falhar no meio, nada fica gravado.

Registros importados:

| Tabela        | Registros |
| ------------- | --------- |
| `cargos`      | 1.092.160 |
| `aposentados` | 411.216   |

### 6. Publicar no Render

O código precisa estar num repositório do GitHub. No Render, crie dois serviços em **New → Web Service**, conectando o repositório. Publique o backend primeiro, porque o endereço dele é usado na configuração do frontend.

Backend:

| Configuração                   | Valor                                     |
| ------------------------------ | ----------------------------------------- |
| Language                       | Docker                                    |
| Dockerfile Path                | `./backend/Dockerfile`                    |
| Docker Build Context Directory | `.` (raiz do repositório)                 |
| Variável `DATABASE_URL`        | String de conexão do Neon, com pooler     |
| Variável `PORT`                | `3000`                                    |

Frontend:

| Configuração                   | Valor                                     |
| ------------------------------ | ----------------------------------------- |
| Language                       | Docker                                    |
| Dockerfile Path                | `./frontend/Dockerfile`                   |
| Docker Build Context Directory | `./frontend`                              |
| Variável `API_BASE_URL`        | Endereço público do backend no Render     |
| Variável `PORT`                | `80`                                      |

O Render repassa as variáveis de ambiente para o build do Docker. O Dockerfile do frontend grava o `API_BASE_URL` no site durante a compilação, então, se o endereço do backend mudar, é preciso refazer o deploy do frontend.

O primeiro build do frontend pode levar alguns minutos, pois o Flutter é baixado dentro do contêiner.

### 7. Verificar a publicação

- `GET <URL do backend>/health/` deve retornar `"database": "connected"`, o que confirma a conexão entre o Render e o Neon.
- `GET <URL do backend>/api/servidores?uf=RS&limit=5` deve retornar servidores.
- A URL do frontend deve abrir a tela de busca.

A URL raiz do backend (`/`) retorna `404`, o que é esperado: a API só tem as rotas `/health/` e `/api/servidores`.

## Endpoints da API

### Health check

```
GET /health/
```

Verifica se a API está em execução e se a conexão com o banco está funcionando.

Resposta de sucesso retorna status `HTTP 200 OK`:

```
{
  "status": "ok",
  "database": "connected"
}
```

Resposta de erro retorna status `HTTP 503 Service Unavailable`:

```
{
  "status": "error",
  "database": "disconnected"
}
```

### Busca de servidores

```
GET /api/servidores?page=x&<filtros>
```

Retorna servidores ativos e aposentados, com paginação. Todos os parâmetros podem ser combinados.

É recomendado sempre enviar a página e pelo menos um filtro de busca (`nome`, `cargo`, `uf` ou `orgao`).

| Parâmetro | Descrição                                                  | Exemplo                     |
| --------- | ---------------------------------------------------------- | --------------------------- |
| `nome`    | Nome do servidor                                           | `nome=JOAO DA SILVA`        |
| `cargo`   | Cargo                                                      | `cargo=PROFESSOR`           |
| `orgao`   | Órgão                                                      | `orgao=MINISTERIO DA SAUDE` |
| `uf`      | Sigla do estado (sempre correspondência exata)             | `uf=SP`                     |
| `similar` | Ativa a busca por similaridade em `nome`, `cargo` e `orgao` | `similar=true`              |
| `limit`   | Registros por página (padrão e máximo: 100)                | `limit=20`                  |
| `page`    | Número da página (padrão: 1)                               | `page=2`                    |

#### Busca exata e busca por similaridade

Sem o parâmetro `similar`, os filtros `nome`, `cargo` e `orgao` exigem correspondência exata com o valor gravado no banco.

Com `similar=true` (ou `similar=1`), esses três filtros passam a usar o operador `ILIKE` do PostgreSQL:

- a comparação não diferencia maiúsculas e minúsculas;
- os acentos do valor pesquisado são removidos com a função `unaccent`, porque os dados estão gravados sem acentos (por exemplo, `JOÃO` encontra `JOAO`);
- o caractere `%` funciona como curinga para qualquer sequência de caracteres, e `_` para um único caractere;
- sem nenhum `%`, o valor precisa corresponder ao texto inteiro, apenas sem diferenciar maiúsculas e minúsculas.

A UF é sempre comparada de forma exata, e o valor é convertido para maiúsculas (`uf=rs` equivale a `uf=RS`).

Na URL, o `%` deve ser enviado como `%25`. No frontend, ao marcar a busca por similaridade, o texto digitado é convertido automaticamente: `Maria Silva` vira `%Maria%Silva%`. Se o texto já tiver `%`, ele é enviado como foi digitado.

Os aposentados não têm UF nos dados de origem. Por isso, uma busca com o filtro `uf` retorna apenas servidores ativos.

Valores inválidos em `limit` e `page` (como texto ou números negativos) são substituídos pelo padrão ou ajustados para o intervalo permitido.

Exemplos:

```
/api/servidores?page=5&uf=SP&limit=80
/api/servidores?page=2&nome=%25silva%25&similar=true
/api/servidores?page=1&cargo=%25professor%25&uf=RS&similar=true
/api/servidores?page=7&cargo=PROFESSOR DO MAGISTERIO SUPERIOR&uf=RS
```

Resposta de sucesso retorna status `HTTP 200 OK`:

```
{
  "data": [
    {
      "nome": "JOAO DA SILVA",
      "cpf": "***.123.456-**",
      "cargo": "PROFESSOR",
      "uf": "SP",
      "orgao": "MINISTERIO DA EDUCACAO",
      "remuneracao": 8500.0
    }
  ],
  "total": 1532
}
```

`total` é a quantidade de registros encontrados com os filtros, considerando todas as páginas.

Os resultados são ordenados por nome, com critérios de desempate fixos, para que a mesma página sempre retorne os mesmos registros.

Erro ao consultar o banco retorna status `HTTP 503 Service Unavailable`:

```
{
  "status": "error",
  "message": "Erro ao consultar banco!"
}
```

Excesso de buscas simultâneas retorna status `HTTP 429 Too Many Requests`:

```
{
  "status": "error",
  "message": "Muitas buscas simultâneas. Tente novamente em instantes."
}
```

## Banco de dados

A view `servidores_busca` junta as tabelas `cargos` e `aposentados` e expõe apenas as colunas usadas pela API: `nome`, `cpf`, `cargo`, `uf`, `orgao` e `remuneracao`. Para os aposentados, a remuneração corresponde ao valor da aposentadoria.

Para que as buscas não precisem percorrer as tabelas inteiras, o `init.sql` cria dois tipos de índice:

- índices de trigramas (`pg_trgm`, do tipo GIN) em nome, cargo e órgão, usados pela busca por similaridade com `%` no início do texto;
- índices comuns (B-tree) em cargo, órgão e UF, usados pela busca exata.

## Limite de buscas simultâneas

Para evitar sobrecarga do banco, o endpoint de busca limita quantas consultas podem ser executadas ao mesmo tempo. Quando todas as vagas estão ocupadas, novas buscas são recusadas imediatamente com `HTTP 429`.

O limite pode ser definido pela variável de ambiente `MAX_BUSCAS_SIMULTANEAS`: no Render, ela é cadastrada no painel do serviço do backend; localmente, pode ser definida no terminal antes de iniciar o backend. Quando ela não está definida, o padrão é o dobro da quantidade de núcleos do processador, adaptando o limite à máquina de execução.

O limite vale para cada worker do Gunicorn. O total de buscas simultâneas é o limite multiplicado pelo número de workers.

### Teste do limitador

Com o backend em execução, o comando abaixo (Bash ou Git Bash) envia 50 requisições simultâneas e mostra a quantidade de respostas por código HTTP:

```bash
( for i in $(seq 1 50); do curl -s -o /dev/null -w "%{http_code}\n" "http://127.0.0.1:3000/api/servidores?nome=%25silva%25&similar=true" & done; wait ) | sort | uniq -c
```

Resultado obtido localmente com `MAX_BUSCAS_SIMULTANEAS=1` e 2 workers (2 vagas no total):

```
      2 200
     48 429
```

As 2 buscas que ocuparam as vagas foram atendidas e as demais foram recusadas, sem falhas no servidor.

## Docker e Gunicorn

Os dois serviços são publicados no Render a partir dos Dockerfiles do repositório.

| Imagem                | Base                                         | Porta |
| --------------------- | -------------------------------------------- | ----- |
| `backend/Dockerfile`  | `python:3.13-slim`, com Gunicorn             | 3000  |
| `frontend/Dockerfile` | Debian para compilar o Flutter, `nginx:alpine` para servir o site | 80 |

O backend utiliza **Gunicorn** como servidor WSGI, permitindo executar a aplicação Flask sem depender do servidor de desenvolvimento.

### Configuração do Gunicorn

O arquivo `backend/Dockerfile` configura o Gunicorn com:

- Endereço: `0.0.0.0:3000`
- Workers: `2`
- Threads por worker: `4`
- Timeout por worker: `60 segundos`
- Aplicação: `server:app`

O Gunicorn é iniciado automaticamente quando o contêiner do backend é executado.

### Testar as imagens localmente (opcional)

Com o Docker Desktop em funcionamento, execute na raiz do projeto:

```
docker build -f backend/Dockerfile -t servidores-backend .
docker run --rm -p 3000:3000 -e DATABASE_URL="<string de conexão>" servidores-backend
```

```
docker build -t servidores-frontend --build-arg API_BASE_URL=http://localhost:3000 frontend
docker run --rm -p 8080:80 servidores-frontend
```

A API fica disponível em `http://localhost:3000` e o frontend em `http://localhost:8080`.

## Execução local (sem Docker)

### Backend

O backend é desenvolvido em Python utilizando Flask para disponibilizar os endpoints da API. A conexão com o PostgreSQL é centralizada no módulo `db.py`, que lê a `DATABASE_URL` do `.env` da raiz do projeto.

Com o ambiente virtual ativado, entre na pasta `backend/` e inicie o servidor Flask:

```
cd backend
python server.py
```

A API estará disponível em `http://127.0.0.1:3000`, conectada ao banco indicado na `DATABASE_URL`.

### Frontend

O frontend foi desenvolvido em Flutter com suporte a Web e Desktop, utilizando Material 3 e arquitetura orientada a funcionalidades (_Feature-First_).

Na pasta `frontend/`, instale as dependências:

```bash
cd frontend
flutter pub get
```

Execute a aplicação na versão Web (Chrome):

```bash
flutter run -d chrome --dart-define=API_BASE_URL=http://127.0.0.1:3000
```

Ou na versão Desktop (Windows):

```bash
flutter run -d windows --dart-define=API_BASE_URL=http://127.0.0.1:3000
```

Caso a porta ou o IP da API sejam alterados, basta ajustar o parâmetro `--dart-define=API_BASE_URL`. Se omitido, o padrão é `http://localhost:3000`. O tempo máximo de espera das buscas pode ser ajustado com `--dart-define=API_TIMEOUT_SEGUNDOS=<segundos>`.

Para gerar os binários de produção:

```bash
flutter build web --release --dart-define=API_BASE_URL=http://127.0.0.1:3000
flutter build windows --release --dart-define=API_BASE_URL=http://127.0.0.1:3000
```

## Testes automatizados

O projeto utiliza **pytest** para executar testes unitários e de integração da API Flask.

Os testes estão organizados no diretório `backend/tests/`:

- `unit/`: verifica filtros, busca por similaridade, paginação, validação de parâmetros, proteção contra SQL Injection e tratamento de erros utilizando um banco simulado
- `integration/`: verifica consultas reais ao PostgreSQL, estrutura dos dados, filtros, busca por similaridade em nome e cargo, paginação e requisições concorrentes
- `conftest.py`: contém as configurações compartilhadas pelos testes, incluindo o cliente de testes do Flask e a conexão simulada com o banco

### Executar os testes

Os testes de integração consultam o banco indicado na `DATABASE_URL` do `.env`, que precisa conter os dados importados. Eles apenas leem os dados, sem alterar nada.

Com o ambiente virtual ativado, entre na pasta do backend:

```
cd backend
```

Execute todos os testes automatizados:

```
python -m pytest tests/ -v -p no:cacheprovider
```

Para executar apenas os testes que não acessam o banco:

```
python -m pytest tests/unit -v -p no:cacheprovider
```

Na execução de 05/12/2026, com o banco do Neon, os **24 testes passaram** (12 unitários e 12 de integração), sem falhas.

### Testes de carga

Foram realizados testes de carga com requisições HTTP reais ao backend executado com Gunicorn, utilizando o script `backend/tests/integration/teste_carga_real.py`. As medições abaixo foram feitas no ambiente local, com o backend e o PostgreSQL em Docker, antes da publicação no Render e no Neon.

Os testes avaliaram três níveis de concorrência:

| Requisições | Simultâneas | Sucessos | Falhas | Tempo médio |
| ----------- | ----------- | -------- | ------ | ----------- |
| 5           | 2           | 5        | 0      | 0,37 s      |
| 10          | 5           | 10       | 0      | 0,72 s      |
| 20          | 10          | 20       | 0      | 1,27 s      |

Todas as 35 requisições foram atendidas com sucesso nas condições testadas.

Para executar o script, mantenha o backend em funcionamento na porta `3000` e, dentro da pasta `backend`, execute:

```
python tests/integration/teste_carga_real.py
```

O endereço testado fica na constante `URL` do script; para testar a API publicada, basta trocá-lo pelo endereço do Render. Por padrão, o script executa a última configuração habilitada, com 20 requisições e até 10 simultâneas. Como o nome do arquivo começa com `teste_`, e não `test_`, o pytest não o executa junto com os demais testes.

Os testes de carga demonstram o comportamento da aplicação nos cenários avaliados, mas não determinam sua capacidade máxima.

## Tecnologias

- Python
- Flask
- Gunicorn
- psycopg
- pandas
- PostgreSQL (extensões `unaccent` e `pg_trgm`)
- Neon
- Flutter
- Nginx
- Docker
- Render

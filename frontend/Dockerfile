# Google maldito não coloca a versão oficial no Docker Hub
FROM debian:bookworm-slim AS build

# 1. Instala ferramentas essenciais do sistema
RUN apt-get update && apt-get install -y \
    curl \
    git \
    unzip \
    xz-utils \
    zip \
    && rm -rf /var/lib/apt/lists/*

# 2. Baixa a versão estável oficial direto do repositório do Google 
RUN git clone --depth 1 -b stable https://github.com/flutter/flutter.git /flutter

# 3. Adiciona o Flutter e o Dart ao PATH do Linux
ENV PATH="/flutter/bin:${PATH}"

# Faz o tar extrair os pacotes do Flutter sem tentar manter o dono original dos arquivos.
# Rodando como root, o tar tenta repassar esse dono, e o build do Render não permite
# (erro "Cannot change ownership to uid ...: Invalid argument" no flutter precache).
ENV TAR_OPTIONS=--no-same-owner

# 4. Configuração de segurança do Git e pré-carregamento dos binários da Web
RUN git config --global --add safe.directory /flutter \
    && flutter precache --web

WORKDIR /app

# 5. Copia as dependências e resolve os pacotes
COPY pubspec.yaml ./
RUN flutter pub get

# 6. Copia todo o código-fonte da aplicação
COPY . .

# 7. Compila para Web com a URL da API e o tempo máximo de espera das buscas
#    No Render, as variáveis de ambiente do serviço chegam aqui automaticamente como ARG.
#    90 s cobre o ~1 minuto que o plano gratuito do Render leva para "acordar" o backend.
ARG API_BASE_URL=http://localhost:3000
ARG API_TIMEOUT_SEGUNDOS=90
RUN flutter build web --release \
    --dart-define=API_BASE_URL=${API_BASE_URL} \
    --dart-define=API_TIMEOUT_SEGUNDOS=${API_TIMEOUT_SEGUNDOS}

# Servidor Nginx de Produção ( Otimização para a versão web compilada do Flutter )
FROM nginx:alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/build/web /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
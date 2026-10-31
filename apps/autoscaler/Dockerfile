FROM node:24.22.2-alpine3.24

# docker-cli + compose plugin: o autoscaler comanda o Docker do HOST atraves
# do socket montado (Docker-outside-of-Docker) - ele mesmo nao roda containers,
# so instrui o daemon do host a faze-lo.
RUN apk add --no-cache docker-cli docker-cli-compose

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund

COPY index.js ./

ENV NODE_ENV=production

# Precisa de root para acessar o Docker socket, que concede controle do host.
CMD ["node", "index.js"]

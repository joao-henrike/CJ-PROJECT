FROM node:24.21.0-alpine3.24

# docker-cli + compose plugin: o autoscaler comanda o Docker do HOST atraves
# do socket montado (Docker-outside-of-Docker) - ele mesmo nao roda containers,
# so instrui o daemon do host a faze-lo.
RUN apk add --no-cache docker-cli docker-cli-compose

WORKDIR /app

COPY package.json ./
RUN npm install --omit=dev --no-audit --no-fund

COPY index.js ./

ENV NODE_ENV=production

CMD ["node", "index.js"]

FROM node:24.22.2-alpine3.24

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund

COPY server.js ./
COPY public ./public

ENV NODE_ENV=production
EXPOSE 3000

USER node
CMD ["node", "server.js"]

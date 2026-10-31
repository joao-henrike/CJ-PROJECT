FROM node:24.22.2-alpine3.24

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund

COPY index.js ./

ENV NODE_ENV=production

USER node
CMD ["node", "index.js"]

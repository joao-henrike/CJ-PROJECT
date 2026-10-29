FROM node:22-bookworm-slim

ENV EXPO_NO_TELEMETRY=1
WORKDIR /app

COPY package.json package-lock.json ./
COPY vendor/deepmerge ./vendor/deepmerge
RUN npm ci --no-audit --no-fund

COPY . .
EXPOSE 8081

CMD ["npm", "run", "start:tunnel"]

FROM node:22-bookworm-slim

ENV EXPO_NO_TELEMETRY=1
WORKDIR /app

COPY package.json ./
RUN npm install --no-audit --no-fund

COPY . .
EXPOSE 8081

CMD ["npm", "run", "start:tunnel"]

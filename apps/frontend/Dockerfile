FROM node:24.22.2-alpine3.24

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund

COPY server.js ./
COPY public ./public

# Git clones/updates performed with a restrictive host umask may yield 0600
# static files. Express runs as 'node' (non-root) and must be able to read
# index.html and all static assets; directories must remain traversable.
RUN chmod -R u=rwX,go=rX /app/public && chmod 644 /app/server.js

ENV NODE_ENV=production
EXPOSE 3000

USER node
CMD ["node", "server.js"]

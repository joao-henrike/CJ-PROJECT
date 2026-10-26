FROM nginx:1.30.6-alpine3.24-slim
RUN apk add --no-cache gettext
COPY nginx.conf /etc/nginx/nginx.conf.template
COPY render-config.sh /usr/local/bin/render-config.sh
RUN chmod 0755 /usr/local/bin/render-config.sh
ENV DNS_RESOLVER=127.0.0.11 FRONTEND_HOST=frontend AUTH_SERVICE_HOST=auth-service ACCOUNTS_API_HOST=accounts-api PAYMENTS_SERVICE_HOST=payments-service
ENTRYPOINT ["/usr/local/bin/render-config.sh"]
CMD ["nginx", "-g", "daemon off;"]

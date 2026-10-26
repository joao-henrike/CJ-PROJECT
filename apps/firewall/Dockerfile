FROM nginx:1.30.6-alpine3.24-slim
RUN apk add --no-cache gettext
COPY nginx.conf /etc/nginx/nginx.conf.template
COPY render-config.sh /usr/local/bin/render-config.sh
RUN chmod 0755 /usr/local/bin/render-config.sh
ENV DNS_RESOLVER=127.0.0.11 GATEWAY_HOST=gateway GATEWAY_STANDBY_HOST=gateway-standby TRUSTED_PROXY_CIDR=172.30.10.10/32
ENTRYPOINT ["/usr/local/bin/render-config.sh"]
CMD ["nginx", "-g", "daemon off;"]

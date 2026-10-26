FROM postgres:16-alpine
COPY db/init/*.sql /migrations/
ENTRYPOINT ["/bin/sh", "-ec"]
CMD ["for file in /migrations/*.sql; do echo \"Applying $file\"; psql -X -v ON_ERROR_STOP=1 -f \"$file\"; done"]

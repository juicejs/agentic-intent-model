# The AIM context server, published as juiceservices/aim-context-server by
# .github/workflows/context-server.yml. The server is in /app, its landing page in /app/web, its data folder
# in /app/data: mount a volume there and keep it.
#   docker build -t aim-context-server .
#   docker run -d --name aim-context-server -p 8080:8080 -v aim-context-data:/app/data aim-context-server
#   docker exec aim-context-server aim-context-server token add --name Anna
FROM node:24-alpine@sha256:8a32c8cf649a49915a66e81e7a609223c708d0adabf288ee3f4077d765542f85

ENV NODE_ENV=production \
    INTENTMODEL_DATA=/app/data \
    PORT=8080

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund && npm cache clean --force
COPY src ./src
COPY web ./web
RUN chmod +x src/cli.js src/server.js \
 && ln -s /app/src/cli.js /usr/local/bin/aim-context-server \
 && mkdir -p /app/data && chown node:node /app/data

USER node
VOLUME /app/data
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD node -e "fetch('http://127.0.0.1:'+(process.env.PORT||8080)+'/healthz').then(r=>process.exit(r.ok?0:1),()=>process.exit(1))"
CMD ["node", "src/server.js"]

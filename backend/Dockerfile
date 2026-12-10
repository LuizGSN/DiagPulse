FROM node:22-alpine

WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev

COPY src ./src
COPY migrations ./migrations
COPY scripts ./scripts

EXPOSE 4000
CMD ["sh", "-c", "node scripts/migrate.js && node src/server.js"]

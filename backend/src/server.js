require('dotenv').config();

const { loadEnv } = require('./config/env');
const { initPool, closePool } = require('./config/db');
const { logger } = require('./config/logger');
const { createApp } = require('./app');

const env = loadEnv();
initPool(env.DATABASE_URL);

const app = createApp(env);
const server = app.listen(env.PORT, () => {
  logger.info(`JáReiniciou? API listening on port ${env.PORT}`, { env: env.NODE_ENV });
});

async function shutdown(signal) {
  logger.info(`Received ${signal}, shutting down gracefully`);
  server.close(async () => {
    await closePool();
    process.exit(0);
  });
}

process.on('SIGINT', () => shutdown('SIGINT'));
process.on('SIGTERM', () => shutdown('SIGTERM'));

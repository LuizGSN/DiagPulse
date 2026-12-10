const { Pool } = require('pg');
const { logger } = require('./logger');

let pool = null;

function createPool(databaseUrl) {
  const instance = new Pool({
    connectionString: databaseUrl,
    max: 15,
    idleTimeoutMillis: 30000,
    connectionTimeoutMillis: 5000,
  });

  instance.on('error', (err) => {
    logger.error('Unexpected PostgreSQL pool error', { message: err.message });
  });

  return instance;
}

function getPool() {
  if (!pool) {
    throw new Error('Database pool has not been initialized');
  }
  return pool;
}

function initPool(databaseUrl) {
  pool = createPool(databaseUrl);
  return pool;
}

async function closePool() {
  if (pool) {
    await pool.end();
    pool = null;
  }
}

module.exports = { createPool, getPool, initPool, closePool };

const express = require('express');
const cors = require('cors');
const helmet = require('helmet');
const rateLimit = require('express-rate-limit');
const swaggerUi = require('swagger-ui-express');

const { getPool } = require('./config/db');
const { swaggerSpec } = require('./docs/swagger');
const { notFoundHandler, errorHandler } = require('./middlewares/errorHandler');
const { createAuthRouter } = require('./modules/auth/auth.routes');
const { createApiKeysRouter } = require('./modules/apiKeys/apiKeys.routes');
const { createUnitsRouter } = require('./modules/units/units.routes');
const { createReportsRouter } = require('./modules/reports/reports.routes');
const { createAnalyticsRouter } = require('./modules/analytics/analytics.routes');

function createApp(env) {
  const app = express();

  app.set('trust proxy', 1);
  app.use(helmet());

  const allowedOrigins = env.CORS_ORIGIN.split(',')
    .map((origin) => origin.trim())
    .filter(Boolean);

  app.use(
    cors({
      origin: (origin, callback) => {
        if (!origin || allowedOrigins.includes(origin)) {
          return callback(null, true);
        }
        return callback(new Error('Origin not allowed by CORS'));
      },
      credentials: true,
    })
  );

  app.use(express.json({ limit: '1mb' }));

  const loginLimiter = rateLimit({
    windowMs: 15 * 60 * 1000,
    max: env.NODE_ENV === 'test' ? 1000 : 20,
    standardHeaders: true,
    legacyHeaders: false,
    message: { error: 'Too many login attempts, please try again later' },
  });

  const ingestLimiter = rateLimit({
    windowMs: 60 * 1000,
    max: env.NODE_ENV === 'test' ? 1000 : 120,
    standardHeaders: true,
    legacyHeaders: false,
    message: { error: 'Ingest rate limit exceeded' },
  });

  app.get('/health', async (req, res) => {
    try {
      await getPool().query('SELECT 1');
      return res.json({ status: 'ok', db: 'connected' });
    } catch {
      return res.status(503).json({ status: 'degraded', db: 'disconnected' });
    }
  });

  app.use('/api/docs', swaggerUi.serve, swaggerUi.setup(swaggerSpec));

  app.use('/api/v1/auth', createAuthRouter(env, loginLimiter));
  app.use('/api/v1/api-keys', createApiKeysRouter(env));
  app.use('/api/v1/units', createUnitsRouter(env));
  app.use('/api/v1/reports', createReportsRouter(env, ingestLimiter));
  app.use('/api/v1/analytics', createAnalyticsRouter(env));

  app.use(notFoundHandler);
  app.use(errorHandler);

  return app;
}

module.exports = { createApp };

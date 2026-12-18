const swaggerJsdoc = require('swagger-jsdoc');

const swaggerSpec = swaggerJsdoc({
  definition: {
    openapi: '3.0.3',
    info: {
      title: 'JáReiniciou? API',
      version: '1.0.0',
      description:
        'REST API for JáReiniciou? (JaReiniciou) station diagnostics ingestion, manual JSON import, and IT support analytics.',
    },
    servers: [{ url: '/api/v1' }],
    components: {
      securitySchemes: {
        bearerAuth: {
          type: 'http',
          scheme: 'bearer',
          bearerFormat: 'JWT',
        },
        apiKeyAuth: {
          type: 'apiKey',
          in: 'header',
          name: 'X-API-Key',
        },
      },
    },
    paths: {
      '/auth/login': {
        post: {
          tags: ['Auth'],
          summary: 'Authenticate dashboard user and return JWT',
          responses: { 200: { description: 'JWT token and user info' }, 401: { description: 'Invalid credentials' } },
        },
      },
      '/reports/ingest': {
        post: {
          tags: ['Reports'],
          summary: 'Ingest diagnostic report from Python CLI agent',
          security: [{ apiKeyAuth: [] }],
          responses: { 201: { description: 'Ingested' }, 200: { description: 'Deduplicated' }, 401: { description: 'Unauthorized' } },
        },
      },
      '/reports/import': {
        post: {
          tags: ['Reports'],
          summary: 'Manually import offline JSON report from dashboard',
          security: [{ bearerAuth: [] }],
          responses: { 201: { description: 'Imported' }, 400: { description: 'Invalid payload' } },
        },
      },
      '/reports': {
        get: {
          tags: ['Reports'],
          summary: 'List diagnostic reports with filters and pagination',
          security: [{ bearerAuth: [] }],
          responses: { 200: { description: 'Paginated report list' } },
        },
      },
      '/analytics/overview': {
        get: {
          tags: ['Analytics'],
          summary: 'Fetch KPIs, top recurring failures, health trend, and hosts needing attention',
          security: [{ bearerAuth: [] }],
          responses: { 200: { description: 'Analytics summary' } },
        },
      },
    },
  },
  apis: [],
});

module.exports = { swaggerSpec };

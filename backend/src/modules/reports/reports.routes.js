const express = require('express');
const { authenticateApiKey, authenticateJwt } = require('../../middlewares/auth');
const { validate } = require('../../middlewares/validate');
const {
  reportPayloadSchema,
  listReportsQuerySchema,
  reportIdParamSchema,
} = require('./reports.schema');
const { ingestReport, listReports, getReportById } = require('./reports.service');

function createReportsRouter(env, ingestLimiter) {
  const router = express.Router();

  router.post(
    '/ingest',
    ingestLimiter,
    authenticateApiKey,
    validate(reportPayloadSchema),
    async (req, res, next) => {
      try {
        const result = await ingestReport(req.body, 'cli_upload');
        return res.status(result.deduplicated ? 200 : 201).json(result);
      } catch (err) {
        return next(err);
      }
    }
  );

  router.post(
    '/import',
    authenticateJwt(env.JWT_SECRET),
    validate(reportPayloadSchema),
    async (req, res, next) => {
      try {
        const result = await ingestReport(req.body, 'manual_import');
        return res.status(result.deduplicated ? 200 : 201).json(result);
      } catch (err) {
        return next(err);
      }
    }
  );

  router.get(
    '/',
    authenticateJwt(env.JWT_SECRET),
    validate(listReportsQuerySchema, 'query'),
    async (req, res, next) => {
      try {
        const data = await listReports(req.query);
        return res.json(data);
      } catch (err) {
        return next(err);
      }
    }
  );

  router.get(
    '/:id',
    authenticateJwt(env.JWT_SECRET),
    validate(reportIdParamSchema, 'params'),
    async (req, res, next) => {
      try {
        const detail = await getReportById(req.params.id);
        if (!detail) {
          return res.status(404).json({ error: 'Report not found' });
        }
        return res.json(detail);
      } catch (err) {
        return next(err);
      }
    }
  );

  return router;
}

module.exports = { createReportsRouter };

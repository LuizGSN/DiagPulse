const express = require('express');
const { z } = require('zod');
const { getPool } = require('../../config/db');
const { authenticateJwt } = require('../../middlewares/auth');
const { validate } = require('../../middlewares/validate');

const overviewQuerySchema = z.object({
  days: z.coerce.number().int().min(1).max(90).default(14),
});

function createAnalyticsRouter(env) {
  const router = express.Router();
  router.use(authenticateJwt(env.JWT_SECRET));

  router.get('/overview', validate(overviewQuerySchema, 'query'), async (req, res, next) => {
    try {
      const { days } = req.query;
      const pool = getPool();

      const kpiRes = await pool.query(
        `SELECT
           COUNT(*)::int AS total_reports,
           COUNT(DISTINCT machine_id)::int AS total_hosts,
           COALESCE(ROUND(AVG(health_score)::numeric, 1), 0)::float AS avg_health_score,
           COUNT(*) FILTER (WHERE overall_status = 'healthy')::int AS healthy_count,
           COUNT(*) FILTER (WHERE overall_status = 'warning')::int AS warning_count,
           COUNT(*) FILTER (WHERE overall_status = 'critical')::int AS critical_count
         FROM diagnostic_reports
         WHERE collected_at >= NOW() - ($1::text || ' days')::interval`,
        [days]
      );

      const topFailuresRes = await pool.query(
        `SELECT
           c.category,
           c.check_name,
           COUNT(*) FILTER (WHERE c.status IN ('warn', 'fail'))::int AS issue_count,
           COUNT(*) FILTER (WHERE c.status = 'fail')::int AS fail_count,
           COUNT(*) FILTER (WHERE c.status = 'warn')::int AS warn_count
         FROM diagnostic_checks c
         JOIN diagnostic_reports r ON r.id = c.report_id
         WHERE r.collected_at >= NOW() - ($1::text || ' days')::interval
           AND c.status IN ('warn', 'fail')
         GROUP BY c.category, c.check_name
         ORDER BY issue_count DESC, fail_count DESC
         LIMIT 8`,
        [days]
      );

      const trendRes = await pool.query(
        `SELECT
           TO_CHAR(DATE_TRUNC('day', collected_at AT TIME ZONE 'UTC'), 'YYYY-MM-DD') AS day,
           COUNT(*)::int AS total,
           ROUND(AVG(health_score)::numeric, 1)::float AS avg_score,
           COUNT(*) FILTER (WHERE overall_status = 'critical')::int AS critical_count
         FROM diagnostic_reports
         WHERE collected_at >= NOW() - ($1::text || ' days')::interval
         GROUP BY DATE_TRUNC('day', collected_at AT TIME ZONE 'UTC')
         ORDER BY day ASC`,
        [days]
      );

      const attentionHostsRes = await pool.query(
        `SELECT DISTINCT ON (machine_id)
           id, hostname, machine_id, unit_code, health_score, overall_status, collected_at
         FROM diagnostic_reports
         WHERE overall_status IN ('warning', 'critical')
         ORDER BY machine_id, collected_at DESC`
      );

      const attentionSorted = attentionHostsRes.rows
        .sort((a, b) => a.health_score - b.health_score)
        .slice(0, 8);

      return res.json({
        windowDays: days,
        kpis: kpiRes.rows[0],
        topFailures: topFailuresRes.rows,
        trend: trendRes.rows,
        attentionHosts: attentionSorted,
      });
    } catch (err) {
      return next(err);
    }
  });

  return router;
}

module.exports = { createAnalyticsRouter };

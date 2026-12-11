const crypto = require('crypto');
const { getPool } = require('../../config/db');
const { HttpError } = require('../../middlewares/errorHandler');

function resolveMachineId(payload) {
  if (payload.host.machine_id && payload.host.machine_id.trim()) {
    return payload.host.machine_id.trim();
  }
  const fallback = crypto
    .createHash('md5')
    .update(payload.host.hostname)
    .digest('hex')
    .slice(0, 12)
    .toUpperCase();
  return `LEGACY-${fallback}`;
}

async function ingestReport(payload, sourceType) {
  const pool = getPool();
  const client = await pool.connect();

  try {
    await client.query('BEGIN');

    const existing = await client.query(
      'SELECT id, external_report_id, machine_id, health_score, overall_status FROM diagnostic_reports WHERE external_report_id = $1 LIMIT 1',
      [payload.report_id]
    );

    if (existing.rows.length > 0) {
      await client.query('COMMIT');
      return {
        report: existing.rows[0],
        deduplicated: true,
      };
    }

    const machineId = resolveMachineId(payload);

    const hostConflict = await client.query(
      `SELECT hostname, machine_id, unit_code
       FROM diagnostic_reports
       WHERE LOWER(hostname) = LOWER($1) AND machine_id <> $2
       LIMIT 1`,
      [payload.host.hostname, machineId]
    );

    if (hostConflict.rows.length > 0) {
      const hit = hostConflict.rows[0];
      throw new HttpError(
        409,
        `Conflito de nomenclatura: o hostname '${payload.host.hostname}' ja pertence a outro computador (${hit.machine_id}). Altere o nome do computador antes de enviar.`,
        'HOSTNAME_CONFLICT',
        {
          conflicting_hostname: hit.hostname,
          conflicting_machine_id: hit.machine_id,
          conflicting_unit_code: hit.unit_code,
        }
      );
    }

    if (payload.unit_code) {
      const codeConflict = await client.query(
        `SELECT hostname, machine_id, unit_code
         FROM diagnostic_reports
         WHERE UPPER(unit_code) = UPPER($1) AND machine_id <> $2
         LIMIT 1`,
        [payload.unit_code, machineId]
      );

      if (codeConflict.rows.length > 0) {
        const hit = codeConflict.rows[0];
        throw new HttpError(
          409,
          `Conflito de nomenclatura: o codigo '${payload.unit_code}' ja pertence a outro computador (${hit.hostname} / ${hit.machine_id}). Informe um codigo exclusivo para esta estacao.`,
          'UNIT_CODE_CONFLICT',
          {
            conflicting_hostname: hit.hostname,
            conflicting_machine_id: hit.machine_id,
            conflicting_unit_code: hit.unit_code,
          }
        );
      }
    }

    let unitId = null;
    if (payload.unit_code) {
      const unitRes = await client.query('SELECT id FROM units WHERE code = $1 LIMIT 1', [
        payload.unit_code,
      ]);
      if (unitRes.rows.length > 0) {
        unitId = unitRes.rows[0].id;
      }
    }

    const insertReportRes = await client.query(
      `INSERT INTO diagnostic_reports (
         external_report_id, schema_version, hostname, machine_id, unit_id, unit_code,
         os_name, os_version, architecture, uptime_seconds, sanitized,
         health_score, overall_status, summary_json, raw_payload_json,
         source_type, collected_at
       )
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17)
       RETURNING id, external_report_id, hostname, machine_id, unit_code, health_score, overall_status, collected_at, ingested_at`,
      [
        payload.report_id,
        payload.schema_version,
        payload.host.hostname,
        machineId,
        unitId,
        payload.unit_code,
        payload.host.os_name,
        payload.host.os_version,
        payload.host.architecture,
        payload.host.uptime_seconds,
        payload.sanitized,
        payload.summary.health_score,
        payload.summary.overall_status,
        JSON.stringify(payload.summary),
        JSON.stringify(payload),
        sourceType,
        payload.collected_at,
      ]
    );

    const insertedReport = insertReportRes.rows[0];

    for (const check of payload.checks) {
      await client.query(
        `INSERT INTO diagnostic_checks (
           report_id, category, check_name, status, metric_value,
           metric_unit, message, details_json, duration_ms
         )
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)`,
        [
          insertedReport.id,
          check.category,
          check.name,
          check.status,
          check.metric_value !== null && check.metric_value !== undefined
            ? String(check.metric_value)
            : null,
          check.metric_unit || null,
          check.message,
          JSON.stringify(check.details || {}),
          check.duration_ms || 0,
        ]
      );
    }

    await client.query('COMMIT');
    return {
      report: insertedReport,
      deduplicated: false,
    };
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

async function listReports({ page, limit, status, unit_code, hostname }) {
  const pool = getPool();
  const conditions = [];
  const params = [];

  if (status) {
    params.push(status);
    conditions.push(`r.overall_status = $${params.length}`);
  }
  if (unit_code) {
    params.push(unit_code.toUpperCase());
    conditions.push(`r.unit_code = $${params.length}`);
  }
  if (hostname) {
    params.push(`%${hostname}%`);
    conditions.push(`r.hostname ILIKE $${params.length}`);
  }

  const whereClause = conditions.length > 0 ? `WHERE ${conditions.join(' AND ')}` : '';
  const offset = (page - 1) * limit;

  const countRes = await pool.query(
    `SELECT COUNT(*)::int AS total FROM diagnostic_reports r ${whereClause}`,
    params
  );
  const total = countRes.rows[0].total;

  const listParams = [...params, limit, offset];
  const { rows } = await pool.query(
    `SELECT
       r.id, r.external_report_id, r.hostname, r.machine_id, r.unit_code, u.name AS unit_name,
       r.os_name, r.os_version, r.sanitized, r.health_score, r.overall_status,
       r.summary_json, r.source_type, r.collected_at, r.ingested_at
     FROM diagnostic_reports r
     LEFT JOIN units u ON u.id = r.unit_id
     ${whereClause}
     ORDER BY r.collected_at DESC
     LIMIT $${listParams.length - 1} OFFSET $${listParams.length}`,
    listParams
  );

  return {
    items: rows,
    pagination: {
      page,
      limit,
      total,
      totalPages: Math.max(1, Math.ceil(total / limit)),
    },
  };
}

async function getReportById(id) {
  const pool = getPool();
  const reportRes = await pool.query(
    `SELECT
       r.id, r.external_report_id, r.schema_version, r.hostname, r.machine_id, r.unit_code,
       u.name AS unit_name, r.os_name, r.os_version, r.architecture,
       r.uptime_seconds, r.sanitized, r.health_score, r.overall_status,
       r.summary_json, r.source_type, r.collected_at, r.ingested_at
     FROM diagnostic_reports r
     LEFT JOIN units u ON u.id = r.unit_id
     WHERE r.id = $1
     LIMIT 1`,
    [id]
  );

  if (reportRes.rows.length === 0) {
    return null;
  }

  const report = reportRes.rows[0];
  const checksRes = await pool.query(
    `SELECT id, category, check_name, status, metric_value, metric_unit, message, details_json, duration_ms
     FROM diagnostic_checks
     WHERE report_id = $1
     ORDER BY category ASC, check_name ASC`,
    [id]
  );

  const historyRes = await pool.query(
    `SELECT id, health_score, overall_status, collected_at
     FROM diagnostic_reports
     WHERE machine_id = $1
     ORDER BY collected_at DESC
     LIMIT 10`,
    [report.machine_id]
  );

  return {
    report,
    checks: checksRes.rows,
    hostHistory: historyRes.rows,
  };
}

module.exports = { ingestReport, listReports, getReportById };

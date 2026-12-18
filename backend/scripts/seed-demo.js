require('dotenv').config();

const crypto = require('crypto');
const bcrypt = require('bcryptjs');
const { initPool, closePool, getPool } = require('../src/config/db');
const { hashApiKey } = require('../src/middlewares/auth');
const { ingestReport } = require('../src/modules/reports/reports.service');

const DEMO_UNITS = [
  { code: 'RECEP-01', name: 'Recepção Guichê 01 (Demo)', description: 'Estação de atendimento recepção 01' },
  { code: 'RECEP-02', name: 'Recepção Guichê 02 (Demo)', description: 'Estação de atendimento recepção 02' },
  { code: 'LAB-01', name: 'Coleta Box 01 (Demo)', description: 'Estação de coleta e impressora térmica' },
  { code: 'LAB-02', name: 'Coleta Box 02 (Demo)', description: 'Estação de coleta e triagem' },
  { code: 'ADM-01', name: 'Faturamento 01 (Demo)', description: 'Estação administrativa 01' },
  { code: 'ADM-02', name: 'Faturamento 02 (Demo)', description: 'Estação administrativa 02' },
];

const DEMO_HOSTS = [
  { hostname: 'WS-RECEP-01', machine_id: 'MID-DEMO00000001', unit: 'RECEP-01', profile: 'spooler_issue' },
  { hostname: 'WS-RECEP-02', machine_id: 'MID-DEMO00000002', unit: 'RECEP-02', profile: 'healthy' },
  { hostname: 'WS-LAB-01', machine_id: 'MID-DEMO00000003', unit: 'LAB-01', profile: 'disk_low' },
  { hostname: 'WS-LAB-02', machine_id: 'MID-DEMO00000004', unit: 'LAB-02', profile: 'healthy' },
  { hostname: 'WS-ADM-01', machine_id: 'MID-DEMO00000005', unit: 'ADM-01', profile: 'dns_slow' },
  { hostname: 'WS-ADM-02', machine_id: 'MID-DEMO00000006', unit: 'ADM-02', profile: 'healthy' },
];

function buildChecksForProfile(profile, dayOffset) {
  const checks = [
    {
      category: 'system',
      name: 'system_uptime',
      status: 'pass',
      metric_value: 2.5 + dayOffset,
      metric_unit: 'days',
      message: `Station uptime is ${(2.5 + dayOffset).toFixed(1)} days`,
      details: {},
      duration_ms: 2,
    },
    {
      category: 'system',
      name: 'cpu_usage',
      status: 'pass',
      metric_value: 24 + (dayOffset % 15),
      metric_unit: '%',
      message: 'CPU load normal',
      details: { logical_cores: 8 },
      duration_ms: 400,
    },
    {
      category: 'system',
      name: 'memory_usage',
      status: profile === 'disk_low' && dayOffset < 3 ? 'warn' : 'pass',
      metric_value: profile === 'disk_low' && dayOffset < 3 ? 88.4 : 61.2,
      metric_unit: '%',
      message: profile === 'disk_low' && dayOffset < 3 ? 'High RAM usage: 88.4%' : 'RAM usage normal: 61.2%',
      details: {},
      duration_ms: 4,
    },
    {
      category: 'system',
      name: 'disk_space_min',
      status: profile === 'disk_low' ? (dayOffset === 0 ? 'fail' : 'warn') : 'pass',
      metric_value: profile === 'disk_low' ? (dayOffset === 0 ? 4.2 : 11.8) : 48.5,
      metric_unit: '%',
      message:
        profile === 'disk_low'
          ? `Low disk space: C:\\ has ${dayOffset === 0 ? '4.2%' : '11.8%'} free`
          : 'Disk space healthy: 48.5% free',
      details: {},
      duration_ms: 6,
    },
    {
      category: 'network',
      name: 'dns_resolution',
      status: profile === 'dns_slow' && dayOffset % 2 === 0 ? 'warn' : 'pass',
      metric_value: profile === 'dns_slow' && dayOffset % 2 === 0 ? 420 : 28,
      metric_unit: 'ms',
      message:
        profile === 'dns_slow' && dayOffset % 2 === 0
          ? 'Partial DNS degradation detected'
          : 'All DNS targets resolved cleanly',
      details: {},
      duration_ms: 42,
    },
    {
      category: 'network',
      name: 'tcp_connectivity',
      status: 'pass',
      metric_value: 19.4,
      metric_unit: 'ms',
      message: 'All TCP endpoints reachable',
      details: {},
      duration_ms: 21,
    },
    {
      category: 'print',
      name: 'print_spooler_service',
      status: profile === 'spooler_issue' && dayOffset < 4 ? 'fail' : 'pass',
      metric_value: profile === 'spooler_issue' && dayOffset < 4 ? 'stopped' : 'running',
      metric_unit: null,
      message:
        profile === 'spooler_issue' && dayOffset < 4
          ? 'Print Spooler is stopped'
          : 'Print Spooler running',
      details: {},
      duration_ms: 5,
    },
    {
      category: 'print',
      name: 'printer_queues',
      status: profile === 'spooler_issue' && dayOffset < 4 ? 'warn' : 'pass',
      metric_value: profile === 'spooler_issue' && dayOffset < 4 ? 14 : 0,
      metric_unit: 'jobs',
      message:
        profile === 'spooler_issue' && dayOffset < 4
          ? '14 queued jobs waiting in thermal label queue'
          : 'All printers ready, 0 queued jobs',
      details: {},
      duration_ms: 110,
    },
    {
      category: 'events',
      name: 'event_log_errors',
      status: profile === 'spooler_issue' && dayOffset === 0 ? 'warn' : 'pass',
      metric_value: profile === 'spooler_issue' && dayOffset === 0 ? 28 : 4,
      metric_unit: 'events',
      message: 'Event log summary collected',
      details: {},
      duration_ms: 150,
    },
  ];

  const passed = checks.filter((c) => c.status === 'pass').length;
  const warnings = checks.filter((c) => c.status === 'warn').length;
  const failed = checks.filter((c) => c.status === 'fail').length;
  const score = Math.max(0, 100 - warnings * 8 - failed * 25);
  const overall_status = score < 60 || failed > 0 ? 'critical' : warnings > 0 ? 'warning' : 'healthy';

  return {
    checks,
    summary: {
      health_score: score,
      overall_status,
      total_checks: checks.length,
      passed,
      warnings,
      failed,
      skipped: 0,
    },
  };
}

async function seedDemo() {
  const dbUrl = process.env.DATABASE_URL;
  if (!dbUrl) {
    throw new Error('DATABASE_URL is required');
  }

  initPool(dbUrl);
  const pool = getPool();

  const adminEmail = process.env.DEMO_ADMIN_EMAIL || 'admin@jareiniciou.local';
  const adminPass = process.env.DEMO_ADMIN_PASSWORD || 'JaReiniciou!Demo2026';
  const demoApiKey = process.env.DEMO_AGENT_API_KEY || 'dp_demo_agent_key_change_in_prod_2026';

  const passHash = await bcrypt.hash(adminPass, 10);
  const userRes = await pool.query(
    `INSERT INTO users (name, email, password_hash, role)
     VALUES ($1, $2, $3, 'admin')
     ON CONFLICT (email) DO UPDATE SET name = EXCLUDED.name
     RETURNING id, email`,
    ['Luiz Gonzaga (Demo Admin)', adminEmail, passHash]
  );

  const keyHash = hashApiKey(demoApiKey);
  await pool.query(
    `INSERT INTO api_keys (label, key_prefix, key_hash, created_by)
     VALUES ($1, $2, $3, $4)
     ON CONFLICT (key_hash) DO NOTHING`,
    ['Default Demo Agent Key', demoApiKey.slice(0, 11), keyHash, userRes.rows[0].id]
  );

  for (const unit of DEMO_UNITS) {
    await pool.query(
      `INSERT INTO units (code, name, description)
       VALUES ($1, $2, $3)
       ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description`,
      [unit.code, unit.name, unit.description]
    );
  }

  await pool.query("DELETE FROM diagnostic_reports WHERE source_type = 'seed'");

  const now = Date.now();
  let insertedCount = 0;

  for (let day = 0; day < 7; day += 1) {
    for (const host of DEMO_HOSTS) {
      const collectedAt = new Date(now - day * 86400 * 1000 - 3600 * 1000).toISOString();
      const hashHex = crypto
        .createHash('sha256')
        .update(`seed-${host.hostname}-day-${day}`)
        .digest('hex');
      const deterministicUuid = `${hashHex.slice(0, 8)}-${hashHex.slice(8, 12)}-4${hashHex.slice(13, 16)}-8${hashHex.slice(17, 20)}-${hashHex.slice(20, 32)}`;

      const { checks, summary } = buildChecksForProfile(host.profile, day);

      const payload = {
        schema_version: '1.0.0',
        report_id: deterministicUuid,
        collected_at: collectedAt,
        unit_code: host.unit,
        sanitized: true,
        host: {
          hostname: host.hostname,
          machine_id: host.machine_id,
          os_name: 'Windows',
          os_version: '10.0.22631',
          architecture: 'AMD64',
          uptime_seconds: 86400 * (day + 1),
        },
        summary,
        checks,
      };

      const res = await ingestReport(payload, 'seed');
      if (!res.deduplicated) {
        insertedCount += 1;
      }
    }
  }

  console.log(`[seed:demo] Admin user ready: ${adminEmail}`);
  console.log(`[seed:demo] Inserted ${insertedCount} demo diagnostic reports`);
  await closePool();
}

if (require.main === module) {
  seedDemo()
    .then(() => process.exit(0))
    .catch(async (err) => {
      console.error('[seed:demo] Failed:', err);
      await closePool();
      process.exit(1);
    });
}

module.exports = { seedDemo };

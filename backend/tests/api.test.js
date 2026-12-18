const crypto = require('crypto');
const bcrypt = require('bcryptjs');
const request = require('supertest');

const { initPool, closePool, getPool } = require('../src/config/db');
const { createApp } = require('../src/app');
const { runMigrations } = require('../scripts/migrate');
const { hashApiKey } = require('../src/middlewares/auth');

const TEST_DATABASE_URL =
  process.env.TEST_DATABASE_URL ||
  'postgresql://postgres:diagpulse_dev@localhost:5432/jareiniciou_test';

const TEST_ENV = {
  NODE_ENV: 'test',
  PORT: 4001,
  DATABASE_URL: TEST_DATABASE_URL,
  JWT_SECRET: 'test-jwt-secret-key-at-least-32-characters-long',
  JWT_EXPIRES_IN: '1h',
  CORS_ORIGIN: 'http://localhost:5173',
  LOG_LEVEL: 'error',
};

describe('JaReiniciou Backend API Integration Tests', () => {
  let app;
  let adminToken;
  let techToken;
  let agentApiKey;

  beforeAll(async () => {
    await runMigrations(TEST_DATABASE_URL);
    initPool(TEST_DATABASE_URL);
    app = createApp(TEST_ENV);

    const pool = getPool();
    await pool.query('TRUNCATE diagnostic_checks, diagnostic_reports, api_keys, units, users CASCADE');

    const adminHash = await bcrypt.hash('AdminPass123!', 10);
    const techHash = await bcrypt.hash('TechPass123!', 10);

    const adminRes = await pool.query(
      `INSERT INTO users (name, email, password_hash, role)
       VALUES ('Admin User', 'admin@test.local', $1, 'admin') RETURNING id`,
      [adminHash]
    );
    await pool.query(
      `INSERT INTO users (name, email, password_hash, role)
       VALUES ('Tech User', 'tech@test.local', $1, 'technician')`,
      [techHash]
    );

    agentApiKey = `dp_${crypto.randomBytes(16).toString('hex')}`;
    await pool.query(
      `INSERT INTO api_keys (label, key_prefix, key_hash, created_by)
       VALUES ('Test Agent', $1, $2, $3)`,
      [agentApiKey.slice(0, 11), hashApiKey(agentApiKey), adminRes.rows[0].id]
    );

    await pool.query(
      `INSERT INTO units (code, name, description) VALUES ('LAB-01', 'Lab Test', 'Test unit')`
    );

    const adminLogin = await request(app)
      .post('/api/v1/auth/login')
      .send({ email: 'admin@test.local', password: 'AdminPass123!' });
    adminToken = adminLogin.body.token;

    const techLogin = await request(app)
      .post('/api/v1/auth/login')
      .send({ email: 'tech@test.local', password: 'TechPass123!' });
    techToken = techLogin.body.token;
  });

  afterAll(async () => {
    await closePool();
  });

  it('GET /health returns database ok', async () => {
    const res = await request(app).get('/health');
    expect(res.status).toBe(200);
    expect(res.body).toEqual({ status: 'ok', db: 'connected' });
  });

  it('rejects invalid login credentials with 401', async () => {
    const res = await request(app)
      .post('/api/v1/auth/login')
      .send({ email: 'admin@test.local', password: 'WrongPassword!' });
    expect(res.status).toBe(401);
  });

  it('enforces RBAC on /api/v1/api-keys (technician gets 403, admin gets 201)', async () => {
    const techRes = await request(app)
      .post('/api/v1/api-keys')
      .set('Authorization', `Bearer ${techToken}`)
      .send({ label: 'Unauthorized Key' });
    expect(techRes.status).toBe(403);

    const adminRes = await request(app)
      .post('/api/v1/api-keys')
      .set('Authorization', `Bearer ${adminToken}`)
      .send({ label: 'Unit Collector Key' });
    expect(adminRes.status).toBe(201);
    expect(adminRes.body.apiKey).toMatch(/^dp_/);
  });

  it('rejects ingest without valid X-API-Key and rejects malformed payload with 400', async () => {
    const noKey = await request(app).post('/api/v1/reports/ingest').send({});
    expect(noKey.status).toBe(401);

    const badPayload = await request(app)
      .post('/api/v1/reports/ingest')
      .set('X-API-Key', agentApiKey)
      .send({ schema_version: '1.0.0', checks: [] });
    expect(badPayload.status).toBe(400);
  });

  it('ingests a valid report idempotently and exposes it in list, detail, and analytics', async () => {
    const reportUuid = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
    const payload = {
      schema_version: '1.0.0',
      report_id: reportUuid,
      collected_at: new Date().toISOString(),
      unit_code: 'LAB-01',
      sanitized: true,
      host: {
        hostname: 'WS-TEST-01',
        machine_id: 'MID-TEST00000001',
        os_name: 'Windows',
        os_version: '10.0.22631',
        architecture: 'AMD64',
        uptime_seconds: 1200,
      },
      summary: {
        health_score: 75,
        overall_status: 'critical',
        total_checks: 2,
        passed: 1,
        warnings: 0,
        failed: 1,
        skipped: 0,
      },
      checks: [
        {
          category: 'system',
          name: 'cpu_usage',
          status: 'pass',
          metric_value: 15.2,
          metric_unit: '%',
          message: 'CPU normal',
          details: {},
          duration_ms: 400,
        },
        {
          category: 'print',
          name: 'print_spooler_service',
          status: 'fail',
          metric_value: 'stopped',
          metric_unit: null,
          message: 'Print Spooler is stopped',
          details: {},
          duration_ms: 5,
        },
      ],
    };

    const first = await request(app)
      .post('/api/v1/reports/ingest')
      .set('X-API-Key', agentApiKey)
      .send(payload);
    expect(first.status).toBe(201);
    expect(first.body.deduplicated).toBe(false);

    const duplicate = await request(app)
      .post('/api/v1/reports/ingest')
      .set('X-API-Key', agentApiKey)
      .send(payload);
    expect(duplicate.status).toBe(200);
    expect(duplicate.body.deduplicated).toBe(true);

    const listRes = await request(app)
      .get('/api/v1/reports?status=critical')
      .set('Authorization', `Bearer ${techToken}`);
    expect(listRes.status).toBe(200);
    expect(listRes.body.items).toHaveLength(1);
    expect(listRes.body.items[0].hostname).toBe('WS-TEST-01');

    const reportId = listRes.body.items[0].id;
    const detailRes = await request(app)
      .get(`/api/v1/reports/${reportId}`)
      .set('Authorization', `Bearer ${techToken}`);
    expect(detailRes.status).toBe(200);
    expect(detailRes.body.checks).toHaveLength(2);
    expect(detailRes.body.hostHistory).toHaveLength(1);

    const analyticsRes = await request(app)
      .get('/api/v1/analytics/overview?days=14')
      .set('Authorization', `Bearer ${techToken}`);
    expect(analyticsRes.status).toBe(200);
    expect(analyticsRes.body.kpis.total_reports).toBe(1);
    expect(analyticsRes.body.topFailures[0].check_name).toBe('print_spooler_service');
  });

  it('allows same machine_id to re-submit, but returns 409 on hostname or code conflict from another machine', async () => {
    const baseCheck = [
      {
        category: 'system',
        name: 'cpu_usage',
        status: 'pass',
        metric_value: 20,
        metric_unit: '%',
        message: 'CPU normal',
        details: {},
        duration_ms: 100,
      },
    ];

    // Same machine_id as previous test ('MID-TEST00000001') with same hostname & unit_code succeeds
    const sameMachineRes = await request(app)
      .post('/api/v1/reports/ingest')
      .set('X-API-Key', agentApiKey)
      .send({
        schema_version: '1.0.0',
        report_id: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
        collected_at: new Date().toISOString(),
        unit_code: 'LAB-01',
        sanitized: true,
        host: {
          hostname: 'WS-TEST-01',
          machine_id: 'MID-TEST00000001',
          os_name: 'Windows',
          os_version: '10.0.22631',
          architecture: 'AMD64',
          uptime_seconds: 2400,
        },
        summary: {
          health_score: 100,
          overall_status: 'healthy',
          total_checks: 1,
          passed: 1,
          warnings: 0,
          failed: 0,
          skipped: 0,
        },
        checks: baseCheck,
      });
    expect(sameMachineRes.status).toBe(201);

    // Different machine_id trying to use the same hostname gets 409 HOSTNAME_CONFLICT
    const hostnameConflictRes = await request(app)
      .post('/api/v1/reports/ingest')
      .set('X-API-Key', agentApiKey)
      .send({
        schema_version: '1.0.0',
        report_id: 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
        collected_at: new Date().toISOString(),
        unit_code: 'LAB-02',
        sanitized: true,
        host: {
          hostname: 'ws-test-01',
          machine_id: 'MID-TEST00000002',
          os_name: 'Windows',
          os_version: '10.0.22631',
          architecture: 'AMD64',
          uptime_seconds: 300,
        },
        summary: {
          health_score: 100,
          overall_status: 'healthy',
          total_checks: 1,
          passed: 1,
          warnings: 0,
          failed: 0,
          skipped: 0,
        },
        checks: baseCheck,
      });
    expect(hostnameConflictRes.status).toBe(409);
    expect(hostnameConflictRes.body.code).toBe('HOSTNAME_CONFLICT');

    // Different machine_id trying to use the same unit_code via /import gets 409 UNIT_CODE_CONFLICT
    const codeConflictRes = await request(app)
      .post('/api/v1/reports/import')
      .set('Authorization', `Bearer ${techToken}`)
      .send({
        schema_version: '1.0.0',
        report_id: 'dddddddd-dddd-4ddd-8ddd-dddddddddddd',
        collected_at: new Date().toISOString(),
        unit_code: 'lab-01',
        sanitized: true,
        host: {
          hostname: 'WS-TEST-02',
          machine_id: 'MID-TEST00000002',
          os_name: 'Windows',
          os_version: '10.0.22631',
          architecture: 'AMD64',
          uptime_seconds: 300,
        },
        summary: {
          health_score: 100,
          overall_status: 'healthy',
          total_checks: 1,
          passed: 1,
          warnings: 0,
          failed: 0,
          skipped: 0,
        },
        checks: baseCheck,
      });
    expect(codeConflictRes.status).toBe(409);
    expect(codeConflictRes.body.code).toBe('UNIT_CODE_CONFLICT');
  });
});

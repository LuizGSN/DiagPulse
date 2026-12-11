const { z } = require('zod');

const checkSchema = z.object({
  category: z.string().trim().min(1).max(48),
  name: z.string().trim().min(1).max(96),
  status: z.enum(['pass', 'warn', 'fail', 'skip']),
  metric_value: z.union([z.number(), z.string(), z.null()]).optional().default(null),
  metric_unit: z.string().max(32).nullable().optional().default(null),
  message: z.string().max(2000),
  details: z.record(z.any()).optional().default({}),
  duration_ms: z.number().int().min(0).max(600000).optional().default(0),
});

const reportPayloadSchema = z.object({
  schema_version: z.literal('1.0.0'),
  report_id: z.string().uuid(),
  collected_at: z.string().datetime({ offset: true }),
  unit_code: z
    .string()
    .trim()
    .regex(/^[A-Za-z0-9_-]{1,32}$/)
    .transform((v) => v.toUpperCase())
    .nullable()
    .optional()
    .default(null),
  sanitized: z.boolean().optional().default(false),
  host: z.object({
    hostname: z.string().trim().min(1).max(128),
    machine_id: z.string().trim().min(4).max(64).optional(),
    os_name: z.string().trim().min(1).max(64),
    os_version: z.string().trim().min(1).max(128),
    architecture: z.string().trim().min(1).max(32),
    uptime_seconds: z.number().int().min(0),
  }),
  summary: z.object({
    health_score: z.number().int().min(0).max(100),
    overall_status: z.enum(['healthy', 'warning', 'critical']),
    total_checks: z.number().int().min(0),
    passed: z.number().int().min(0),
    warnings: z.number().int().min(0),
    failed: z.number().int().min(0),
    skipped: z.number().int().min(0),
  }),
  checks: z.array(checkSchema).min(1).max(100),
});

const listReportsQuerySchema = z.object({
  page: z.coerce.number().int().min(1).default(1),
  limit: z.coerce.number().int().min(1).max(100).default(20),
  status: z.enum(['healthy', 'warning', 'critical']).optional(),
  unit_code: z.string().trim().max(32).optional(),
  hostname: z.string().trim().max(128).optional(),
});

const reportIdParamSchema = z.object({
  id: z.string().uuid(),
});

module.exports = {
  reportPayloadSchema,
  listReportsQuerySchema,
  reportIdParamSchema,
};

const express = require('express');
const { z } = require('zod');
const { getPool } = require('../../config/db');
const { authenticateJwt, requireRole } = require('../../middlewares/auth');
const { validate } = require('../../middlewares/validate');

const createUnitSchema = z.object({
  code: z
    .string()
    .trim()
    .regex(/^[A-Za-z0-9_-]{2,32}$/, 'Code must be 2-32 alphanumeric chars, - or _')
    .transform((v) => v.toUpperCase()),
  name: z.string().trim().min(2).max(120),
  description: z.string().trim().max(255).optional().default(''),
});

function createUnitsRouter(env) {
  const router = express.Router();
  router.use(authenticateJwt(env.JWT_SECRET));

  router.get('/', async (req, res, next) => {
    try {
      const pool = getPool();
      const { rows } = await pool.query(
        'SELECT id, code, name, description, created_at FROM units ORDER BY code ASC'
      );
      return res.json({ items: rows });
    } catch (err) {
      return next(err);
    }
  });

  router.post('/', requireRole('admin'), validate(createUnitSchema), async (req, res, next) => {
    try {
      const pool = getPool();
      const { rows } = await pool.query(
        `INSERT INTO units (code, name, description)
         VALUES ($1, $2, $3)
         RETURNING id, code, name, description, created_at`,
        [req.body.code, req.body.name, req.body.description || null]
      );
      return res.status(201).json({ item: rows[0] });
    } catch (err) {
      if (err.code === '23505') {
        return res.status(409).json({ error: `Unit code '${req.body.code}' already exists` });
      }
      return next(err);
    }
  });

  return router;
}

module.exports = { createUnitsRouter };

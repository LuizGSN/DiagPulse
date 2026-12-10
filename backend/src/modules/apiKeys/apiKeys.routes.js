const crypto = require('crypto');
const express = require('express');
const { z } = require('zod');
const { getPool } = require('../../config/db');
const { authenticateJwt, requireRole, hashApiKey } = require('../../middlewares/auth');
const { validate } = require('../../middlewares/validate');

const createKeySchema = z.object({
  label: z.string().trim().min(2).max(120),
});

const idParamSchema = z.object({
  id: z.string().uuid(),
});

function createApiKeysRouter(env) {
  const router = express.Router();
  router.use(authenticateJwt(env.JWT_SECRET), requireRole('admin'));

  router.get('/', async (req, res, next) => {
    try {
      const pool = getPool();
      const { rows } = await pool.query(
        'SELECT id, label, key_prefix, active, last_used_at, created_at FROM api_keys ORDER BY created_at DESC'
      );
      return res.json({ items: rows });
    } catch (err) {
      return next(err);
    }
  });

  router.post('/', validate(createKeySchema), async (req, res, next) => {
    try {
      const rawKey = `dp_${crypto.randomBytes(24).toString('hex')}`;
      const keyPrefix = rawKey.slice(0, 11);
      const keyHash = hashApiKey(rawKey);

      const pool = getPool();
      const { rows } = await pool.query(
        `INSERT INTO api_keys (label, key_prefix, key_hash, created_by)
         VALUES ($1, $2, $3, $4)
         RETURNING id, label, key_prefix, active, created_at`,
        [req.body.label, keyPrefix, keyHash, req.user.id]
      );

      return res.status(201).json({
        item: rows[0],
        apiKey: rawKey,
      });
    } catch (err) {
      return next(err);
    }
  });

  router.delete('/:id', validate(idParamSchema, 'params'), async (req, res, next) => {
    try {
      const pool = getPool();
      const { rows } = await pool.query(
        'UPDATE api_keys SET active = FALSE WHERE id = $1 RETURNING id, label, active',
        [req.params.id]
      );

      if (rows.length === 0) {
        return res.status(404).json({ error: 'API key not found' });
      }

      return res.json({ item: rows[0] });
    } catch (err) {
      return next(err);
    }
  });

  return router;
}

module.exports = { createApiKeysRouter };

const express = require('express');
const bcrypt = require('bcryptjs');
const jwt = require('jsonwebtoken');
const { z } = require('zod');
const { getPool } = require('../../config/db');
const { validate } = require('../../middlewares/validate');
const { authenticateJwt } = require('../../middlewares/auth');

const loginSchema = z.object({
  email: z.string().email().max(160),
  password: z.string().min(6).max(128),
});

function createAuthRouter(env, loginLimiter) {
  const router = express.Router();

  router.post('/login', loginLimiter, validate(loginSchema), async (req, res, next) => {
    try {
      const { email, password } = req.body;
      const pool = getPool();
      const { rows } = await pool.query(
        'SELECT id, name, email, password_hash, role FROM users WHERE LOWER(email) = LOWER($1) LIMIT 1',
        [email]
      );

      if (rows.length === 0) {
        return res.status(401).json({ error: 'Invalid email or password' });
      }

      const user = rows[0];
      const matches = await bcrypt.compare(password, user.password_hash);
      if (!matches) {
        return res.status(401).json({ error: 'Invalid email or password' });
      }

      const token = jwt.sign(
        { sub: user.id, email: user.email, name: user.name, role: user.role },
        env.JWT_SECRET,
        { expiresIn: env.JWT_EXPIRES_IN }
      );

      return res.json({
        token,
        user: {
          id: user.id,
          name: user.name,
          email: user.email,
          role: user.role,
        },
      });
    } catch (err) {
      return next(err);
    }
  });

  router.get('/me', authenticateJwt(env.JWT_SECRET), (req, res) => {
    return res.json({ user: req.user });
  });

  return router;
}

module.exports = { createAuthRouter };

const crypto = require('crypto');
const jwt = require('jsonwebtoken');
const { getPool } = require('../config/db');

function hashApiKey(rawKey) {
  return crypto.createHash('sha256').update(rawKey).digest('hex');
}

function authenticateJwt(jwtSecret) {
  return (req, res, next) => {
    const authHeader = req.headers.authorization;
    if (!authHeader || !authHeader.startsWith('Bearer ')) {
      return res.status(401).json({ error: 'Missing or invalid Authorization header' });
    }

    const token = authHeader.slice(7).trim();
    try {
      const payload = jwt.verify(token, jwtSecret);
      req.user = {
        id: payload.sub,
        email: payload.email,
        name: payload.name,
        role: payload.role,
      };
      return next();
    } catch {
      return res.status(401).json({ error: 'Invalid or expired token' });
    }
  };
}

function requireRole(...allowedRoles) {
  return (req, res, next) => {
    if (!req.user || !allowedRoles.includes(req.user.role)) {
      return res.status(403).json({ error: 'Forbidden: insufficient permissions' });
    }
    return next();
  };
}

async function authenticateApiKey(req, res, next) {
  const rawKey = req.headers['x-api-key'];
  if (typeof rawKey !== 'string' || rawKey.trim().length < 16) {
    return res.status(401).json({ error: 'Missing or malformed X-API-Key header' });
  }

  const incomingHash = hashApiKey(rawKey.trim());
  try {
    const pool = getPool();
    const { rows } = await pool.query(
      'SELECT id, label, key_hash, active FROM api_keys WHERE key_hash = $1 AND active = TRUE LIMIT 1',
      [incomingHash]
    );

    if (rows.length === 0) {
      return res.status(401).json({ error: 'Invalid or revoked API key' });
    }

    const storedBuf = Buffer.from(rows[0].key_hash, 'hex');
    const incomingBuf = Buffer.from(incomingHash, 'hex');
    if (storedBuf.length !== incomingBuf.length || !crypto.timingSafeEqual(storedBuf, incomingBuf)) {
      return res.status(401).json({ error: 'Invalid or revoked API key' });
    }

    await pool.query('UPDATE api_keys SET last_used_at = NOW() WHERE id = $1', [rows[0].id]);
    req.agentKey = { id: rows[0].id, label: rows[0].label };
    return next();
  } catch (err) {
    return next(err);
  }
}

module.exports = {
  hashApiKey,
  authenticateJwt,
  requireRole,
  authenticateApiKey,
};

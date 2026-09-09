// user-service/index.js
// Node.js + Express + PostgreSQL microservice
// Manages team members for the Scrum Task Management Board
// NOTE: All config (DB host/user/pass, port) comes from environment variables.
// Nothing is hardcoded, per the architectural constraints.

const express = require('express');
const cors = require('cors');
const { Pool } = require('pg');
require('dotenv').config();

const app = express();
app.use(cors());
app.use(express.json());

const PORT = process.env.PORT || 5001;

// PostgreSQL connection pool - all values from environment variables
const pool = new Pool({
  host: process.env.DB_HOST,
  port: process.env.DB_PORT || 5432,
  user: process.env.DB_USER,
  password: process.env.DB_PASSWORD,
  database: process.env.DB_NAME,
});

// Create table on startup if it doesn't exist
async function initDb() {
  const createTable = `
    CREATE TABLE IF NOT EXISTS users (
      id SERIAL PRIMARY KEY,
      name VARCHAR(100) NOT NULL,
      email VARCHAR(150) UNIQUE NOT NULL,
      role VARCHAR(50) DEFAULT 'member',
      created_at TIMESTAMP DEFAULT NOW()
    );
  `;
  let retries = 10;
  while (retries) {
    try {
      await pool.query(createTable);
      console.log('[user-service] Connected to PostgreSQL and ensured users table exists.');
      break;
    } catch (err) {
      console.log(`[user-service] DB not ready yet, retrying... (${retries} left)`);
      retries -= 1;
      await new Promise((res) => setTimeout(res, 3000));
    }
  }
}

// Health check endpoint (used by API Gateway / Docker healthchecks)
app.get('/health', (req, res) => {
  res.json({ status: 'ok', service: 'user-service' });
});

// Create a user
app.post('/users', async (req, res) => {
  const { name, email, role } = req.body;
  if (!name || !email) {
    return res.status(400).json({ error: 'name and email are required' });
  }
  try {
    const result = await pool.query(
      'INSERT INTO users (name, email, role) VALUES ($1, $2, $3) RETURNING *',
      [name, email, role || 'member']
    );
    res.status(201).json(result.rows[0]);
  } catch (err) {
    console.error(err);
    res.status(500).json({ error: err.message });
  }
});

// List all users
app.get('/users', async (req, res) => {
  try {
    const result = await pool.query('SELECT * FROM users ORDER BY id ASC');
    res.json(result.rows);
  } catch (err) {
    console.error(err);
    res.status(500).json({ error: err.message });
  }
});

// Get single user by id
app.get('/users/:id', async (req, res) => {
  try {
    const result = await pool.query('SELECT * FROM users WHERE id = $1', [req.params.id]);
    if (result.rows.length === 0) return res.status(404).json({ error: 'User not found' });
    res.json(result.rows[0]);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// Delete a user
app.delete('/users/:id', async (req, res) => {
  try {
    await pool.query('DELETE FROM users WHERE id = $1', [req.params.id]);
    res.status(204).send();
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

initDb().then(() => {
  app.listen(PORT, () => {
    console.log(`[user-service] Running on port ${PORT}`);
  });
});

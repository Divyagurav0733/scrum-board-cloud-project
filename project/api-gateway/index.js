// api-gateway/index.js
// Node.js + Express API Gateway
// This is the SOLE entry point for the application. It receives all
// frontend requests and routes them to the correct backend VM/microservice.
// Backend service locations come entirely from environment variables -
// no IPs or ports are hardcoded, so the same image can be deployed against
// any set of backend VMs just by changing env vars.

const express = require('express');
const cors = require('cors');
const { createProxyMiddleware } = require('http-proxy-middleware');
require('dotenv').config();

const app = express();
app.use(cors());

const PORT = process.env.PORT || 8080;

// URLs of the backend microservices - injected via environment variables.
// In production these would point at the private/internal IP of each VM,
// e.g. http://10.0.1.5:5001
const USER_SERVICE_URL = process.env.USER_SERVICE_URL || 'http://user-service:5001';
const TASK_SERVICE_URL = process.env.TASK_SERVICE_URL || 'http://task-service:5002';

app.get('/health', (req, res) => {
  res.json({ status: 'ok', service: 'api-gateway', routes: ['/api/users', '/api/tasks'] });
});

// Route all /api/users/* traffic to the user-service (Node.js + PostgreSQL)
app.use(
  '/api/users',
  createProxyMiddleware({
    target: USER_SERVICE_URL,
    changeOrigin: true,
    pathRewrite: { '^/api/users': '/users' },
    logLevel: 'warn',
  })
);

// Route all /api/tasks/* traffic to the task-service (Python Flask + MySQL)
app.use(
  '/api/tasks',
  createProxyMiddleware({
    target: TASK_SERVICE_URL,
    changeOrigin: true,
    pathRewrite: { '^/api/tasks': '/tasks' },
    logLevel: 'warn',
  })
);

app.listen(PORT, () => {
  console.log(`[api-gateway] Running on port ${PORT}`);
  console.log(`[api-gateway] -> /api/users routed to ${USER_SERVICE_URL}`);
  console.log(`[api-gateway] -> /api/tasks routed to ${TASK_SERVICE_URL}`);
});

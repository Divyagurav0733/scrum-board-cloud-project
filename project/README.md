# Scrum Task Management Board — Cloud Deployment (CSA6402)

This solves Q1 end-to-end: build a Kanban-style Scrum board, containerize it,
and deploy it across separate cloud VMs.

## 1. Architecture (maps directly to the paper's constraints)

| Component | Language / Tech | Database | Deployed on |
|---|---|---|---|
| `frontend` | HTML/CSS/JS (static, served by Nginx) | — | VM 4 |
| `api-gateway` | Node.js + Express | — | VM 3 |
| `user-service` | Node.js + Express | PostgreSQL | VM 1 (service + DB together) |
| `task-service` | Python + Flask | MySQL | VM 2 (service + DB together) |

Why this satisfies every constraint:

1. **VM Distribution** — `user-service` + PostgreSQL live on VM 1; `task-service`
   + MySQL live on VM 2. Each backend microservice is co-located with its own
   dedicated database, each pair on its own VM.
2. **System limits** — exactly 2 backend microservices (min 2, max 4 ✅), plus
   one frontend and one API Gateway (excluded from the count as instructed).
3. **Routing** — `api-gateway` is the *only* component the frontend talks to.
   It proxies `/api/users/*` → user-service and `/api/tasks/*` → task-service.
4. **Configuration** — no IPs, hostnames, or DB passwords are hardcoded
   anywhere in the code. Every service reads `DB_HOST`, `DB_USER`,
   `DB_PASSWORD`, `USER_SERVICE_URL`, etc. from environment variables
   (see each service's `.env.example`).
5. **Two languages, two databases** — user-service is Node.js/PostgreSQL,
   task-service is Python/MySQL.

```
Browser ──► Frontend (Nginx, VM4)
               │  calls API_GATEWAY_URL
               ▼
        API Gateway (Node.js, VM3)
          │                    │
   /api/users            /api/tasks
          │                    │
          ▼                    ▼
  user-service (Node.js)   task-service (Python/Flask)
  + PostgreSQL  (VM1)      + MySQL        (VM2)
```

## 2. Project layout

```
project/
├── docker-compose.yml        # local integration test of all 4 "VMs"
├── .env.example
├── user-service/             # Node.js + Express + PostgreSQL
│   ├── index.js
│   ├── package.json
│   ├── Dockerfile
│   └── .env.example
├── task-service/              # Python + Flask + MySQL
│   ├── app.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── api-gateway/                # Node.js + Express (routing only)
│   ├── index.js
│   ├── package.json
│   ├── Dockerfile
│   └── .env.example
└── frontend/                   # static Kanban UI
    ├── index.html
    ├── env.sh                  # injects API_GATEWAY_URL at container start
    └── Dockerfile
```

## 3. Step 1 — Run it locally first with Docker Compose (sanity check)

This isn't the graded deployment, but you should confirm everything works
before spending time on cloud VMs.

```bash
cd project
cp .env.example .env            # edit passwords if you like
docker compose build
docker compose up -d
docker compose ps               # all 6 containers should be "Up"
```

Open **http://localhost:3000** — you should see the board. Add a member,
add a task, drag it through statuses using the dropdown.

Quick API sanity checks:
```bash
curl http://localhost:8080/health
curl -X POST http://localhost:8080/api/users \
  -H "Content-Type: application/json" \
  -d '{"name":"Asha Rao","email":"asha@example.com"}'
curl http://localhost:8080/api/tasks
```
📸 **Take a screenshot** of `docker compose ps` and the board loading — this
goes in your submission document.

## 4. Step 2 — Git workflow (1 mark)

```bash
cd project
git init
git add .
git commit -m "Initial commit: scrum board microservices, gateway, frontend"

# create a repo on GitHub, then:
git remote add origin https://github.com/<your-username>/scrum-board-cloud.git
git branch -M main
git push -u origin main
```
Use a `.gitignore` (included) so `node_modules/`, `__pycache__/`, and `.env`
are never committed. Make a few incremental commits (e.g., "add user-service",
"add task-service", "add api-gateway", "add frontend", "docker-compose for
local testing") rather than one giant commit — it demonstrates real workflow.
📸 Screenshot your GitHub repo with commit history.

## 5. Step 3 — Provision 4 cloud VMs

Use any provider with a free tier (Oracle Cloud Always Free, AWS EC2 free
tier, GCP free tier, Azure free tier). Create **4 VMs**, Ubuntu 22.04, each
with a public/floating IP and these ports opened in the security group:

| VM | Purpose | Open inbound ports |
|---|---|---|
| VM1 | user-service + PostgreSQL | 22 (SSH), 5001 |
| VM2 | task-service + MySQL | 22 (SSH), 5002 |
| VM3 | api-gateway | 22 (SSH), 8080 |
| VM4 | frontend | 22 (SSH), 80 |

Note each VM's **private IP** (for VM-to-VM traffic, cheaper/faster and more
secure than routing over public IPs) — you'll plug these into env vars.
If your provider doesn't give you a private network, use public IPs instead
and restrict the security-group rules to only allow traffic from the other
VMs' IPs.

📸 Screenshot the 4 running VM instances in your cloud console.

## 6. Step 4 — Install Docker on every VM

SSH into each VM and run:
```bash
sudo apt update && sudo apt install -y docker.io docker-compose-plugin
sudo systemctl enable --now docker
sudo usermod -aG docker $USER   # log out/in after this
```

## 7. Step 5 — Deploy VM1 (user-service + PostgreSQL)

```bash
# on VM1
git clone https://github.com/<your-username>/scrum-board-cloud.git
cd scrum-board-cloud/user-service

docker network create user-net

docker run -d --name user-db --network user-net \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=<choose-a-strong-password> \
  -e POSTGRES_DB=userdb \
  -v user_db_data:/var/lib/postgresql/data \
  postgres:16-alpine

docker build -t user-service .

docker run -d --name user-service --network user-net \
  -p 5001:5001 \
  -e PORT=5001 \
  -e DB_HOST=user-db \
  -e DB_PORT=5432 \
  -e DB_USER=postgres \
  -e DB_PASSWORD=<same-password-as-above> \
  -e DB_NAME=userdb \
  user-service
```
Verify: `curl http://localhost:5001/health` should return `{"status":"ok"...}`.
📸 Screenshot `docker ps` on VM1 and the curl output.

## 8. Step 6 — Deploy VM2 (task-service + MySQL)

```bash
# on VM2
git clone https://github.com/<your-username>/scrum-board-cloud.git
cd scrum-board-cloud/task-service

docker network create task-net

docker run -d --name task-db --network task-net \
  -e MYSQL_ROOT_PASSWORD=<choose-a-strong-password> \
  -e MYSQL_DATABASE=taskdb \
  -v task_db_data:/var/lib/mysql \
  mysql:8.4

docker build -t task-service .

docker run -d --name task-service --network task-net \
  -p 5002:5002 \
  -e PORT=5002 \
  -e DB_HOST=task-db \
  -e DB_PORT=3306 \
  -e DB_USER=root \
  -e DB_PASSWORD=<same-password-as-above> \
  -e DB_NAME=taskdb \
  task-service
```
Verify: `curl http://localhost:5002/health`.
📸 Screenshot `docker ps` on VM2 and the curl output.

## 9. Step 7 — Deploy VM3 (API Gateway)

```bash
# on VM3
git clone https://github.com/<your-username>/scrum-board-cloud.git
cd scrum-board-cloud/api-gateway

docker build -t api-gateway .

docker run -d --name api-gateway \
  -p 8080:8080 \
  -e PORT=8080 \
  -e USER_SERVICE_URL=http://<VM1_PRIVATE_IP>:5001 \
  -e TASK_SERVICE_URL=http://<VM2_PRIVATE_IP>:5002 \
  api-gateway
```
Verify: `curl http://<VM3_IP>:8080/api/users` and `curl http://<VM3_IP>:8080/api/tasks`
should reach through to the backend VMs.
📸 Screenshot this working.

## 10. Step 8 — Deploy VM4 (Frontend)

```bash
# on VM4
git clone https://github.com/<your-username>/scrum-board-cloud.git
cd scrum-board-cloud/frontend

docker build -t frontend .

docker run -d --name frontend \
  -p 80:80 \
  -e API_GATEWAY_URL=http://<VM3_PUBLIC_IP>:8080 \
  frontend
```
Open `http://<VM4_PUBLIC_IP>` in a browser — the full Scrum board should load,
talking only to VM3, which fans out to VM1 and VM2.

📸 Screenshot the final working board in your browser, with the URL bar
showing VM4's public IP.

## 11. Step 9 — Exercise the app for your proof-of-execution document

1. Add 2–3 team members.
2. Create several tasks, assign them to different members.
3. Move tasks: To-Do → In Progress → Done using the dropdown.
4. Refresh the page — confirm data persisted (proves the databases are
   durable and correctly wired via env vars, not in-memory).
5. `docker ps` on each of the 4 VMs, showing the right containers on the
   right machine.

Assemble all the screenshots above, in order, into your submission
document (Word/PDF), with a one-line caption under each.

## 12. Assumptions stated (mention these in your submission)

- Free-tier cloud VMs (Oracle Cloud / AWS / GCP) are acceptable "Cloud VMs"
  for this exercise.
- Passwords used here are placeholders — replace with strong values and
  never commit them; only `.env.example` files are committed to Git.
- Polling (every 5s) is used on the frontend for simplicity instead of
  WebSockets, since real-time sync wasn't a stated requirement.
- Each VM opens only the single port it needs, tightened to trusted source
  IPs where the provider's security group supports it.

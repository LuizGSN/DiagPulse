# JáReiniciou? — Diagnóstico Rápido & Operações de Suporte TI

**JáReiniciou?** *(internamente `jareiniciou`)* é uma plataforma criada para acelerar a triagem de chamados de **Suporte Técnico (N1/N2)** e dar visibilidade proativa sobre a saúde das estações de trabalho.

Combina um **agente CLI somente leitura em Python** (que roda em segundos na máquina atendida e gera relatórios offline em **HTML** e **JSON**) com um **backend REST em Node.js + PostgreSQL** e um **dashboard web em React + TypeScript**.

---

## Arquitetura

```text
Estação Windows (Python CLI) ──▶ report.html (anexo offline em chamados)
                             └──▶ report.json ──(HTTPS + X-API-Key ou Importação Manual)──▶ API Node.js + PostgreSQL ──▶ Dashboard React + TS
```

### Módulos
1. **`agent/` (Python 3.12+):**
   - Coleta **100% somente leitura** com cálculo determinístico de **Health Score (0–100)**.
   - Verificações: Uptime, CPU, RAM, Espaço em Disco, Interfaces/Gateway/DNS, Ping ICMP, Portas TCP configuráveis, Status do **Print Spooler**, Filas de Impressoras, Serviços Críticos, Top Processos por RAM (sem ler linha de comando) e agregação de Eventos Críticos do Windows (24h).
   - Modo `--sanitize` para mascarar hostname (hash determinístico), IPs internos e caminhos de usuário (`C:\Users\<USER>`), atendendo boas práticas de privacidade/LGPD.
   - Gera `report.html` standalone (XSS-safe com `html.escape`) e `report.json` versionado (`schema_version: "1.0.0"`).

2. **`backend/` (Node.js + Express + PostgreSQL + Zod):**
   - Validação estrita de contratos com `zod` e SQL parametrizado via `pg`.
   - Autenticação separada: **JWT** (`bcryptjs` + RBAC `admin`/`technician`) para o dashboard e **`X-API-Key`** (armazenada com hash SHA-256 + `timingSafeEqual`) para uploads do agente.
   - Ingestão idempotente (`external_report_id` único), importação manual de JSON offline, analytics (KPIs, Pareto de falhas recorrentes, tendência temporal, estações em atenção) e documentação OpenAPI em `/api/docs`.

3. **`frontend/` (React 19 + TypeScript + Vite + Recharts):**
   - Tema Claro/Escuro persistente.
   - Visão Geral Operacional com gráficos de falhas mais frequentes e evolução de score.
   - Histórico filtrável de diagnósticos + modal para importar relatórios `.json` gerados offline.
   - Detalhe técnico da estação com histórico comparativo e botão **"Copiar para Chamado"**.
   - Gestão de Unidades/Setores e emissão/revogação de API Keys (perfil `admin`).

## Telas do Dashboard

**Visão Geral Operacional** — KPIs, falhas mais frequentes, evolução do health score e estações que precisam de atenção.

![Visão Geral Operacional do JaReiniciou](docs/images/dashboard-visao-geral.png)

**Histórico de Diagnósticos** — relatórios enviados pelas estações, com filtros.

![Histórico de Diagnósticos](docs/images/historico-diagnosticos.png)

**Detalhe da Estação** — diagnóstico completo, com botão **"Copiar para Chamado"** para colar no GLPI.

![Detalhe da Estação](docs/images/detalhe-estacao.png)

**Relatório Offline do Agente** — HTML standalone gerado na própria estação, para anexar em chamados.

![Relatório Offline do Agente](docs/images/relatorio-agente.png)

**Login (modo demo)**

![Login em modo demo](docs/images/login-demo.png)

**Dashboard no celular**

<img src="docs/images/dashboard-mobile-graficos.png" width="360" alt="Dashboard do JaReiniciou no celular" />

---

## Como Rodar Localmente

### Opção 1: Docker Compose (Tudo em Containers)
```bash
docker compose up --build
```
- Frontend: `http://localhost:8080`
- Backend API + Swagger: `http://localhost:4000/api/docs`

Para popular os dados fictícios de demonstração no container do backend:
```bash
docker compose exec backend npm run seed:demo
```

### Opção 2: Desenvolvimento Local

#### 1. Banco e Backend (`backend/`)
```bash
cd backend
cp .env.example .env
npm install
npm run migrate
npm run seed:demo
npm run dev
```

#### 2. Dashboard Web (`frontend/`)
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```
Acesse `http://localhost:5173`. Quando `VITE_DEMO_MODE=true`, a tela de login exibe o botão **Preencher credenciais Demo**.

#### 3. Agente Diagnóstico (`agent/`)
```bash
cd agent
python -m venv .venv
.\.venv\Scripts\activate
pip install -e .
cp jareiniciou.config.example.json jareiniciou.config.json

# Execução offline (gera JSON + HTML em ./output)
jareiniciou run --unit RECEP-01 --sanitize

# Execução com envio direto para a API
jareiniciou run --unit RECEP-01 --upload --server http://localhost:4000 --api-key SUA_CHAVE
```

#### 4. Uso via Pasta de Rede (SMB / Executável Portátil Windows)
Para rodar nas estações sem precisar instalar Python em cada computador:
1. Gere o executável único (`agent/dist/jareiniciou.exe`):
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\agent\scripts\build_exe.ps1
   ```
2. Copie para a pasta de rede somente leitura da equipe de TI:
   - `agent/dist/jareiniciou.exe`
   - `jareiniciou.config.json` (criado localmente a partir de `jareiniciou.config.example.json`)
   - `agent/scripts/Executar_JaReiniciou.example.bat` (renomeado para `Executar_JaReiniciou.bat`)
3. Ao dar dois cliques em `Executar_JaReiniciou.bat` na estação atendida, o script usa `%~dp0` (compatível com caminhos UNC `\\SERVIDOR\...`), solicita o código exclusivo da estação e grava o `.json` e `.html` organizados por subpastas de unidade em `Relatorios\` (com fallback para `%TEMP%\JaReiniciou`).

#### 5. Sincronização Automática (`Relatorios\` → Dashboard)
Para enviar automaticamente os relatórios salvos na pasta de rede para o Dashboard (sem duplicar coletas já enviadas):
```powershell
jareiniciou sync --source-dir "\\SERVIDOR\TI\JaReiniciou\Relatorios" --server http://localhost:4000 --api-key SUA_CHAVE --state-file "$env:LOCALAPPDATA\JaReiniciou\sync_state.json"
```
Você também pode agendar [Sync_Relatorios.example.ps1](agent/scripts/Sync_Relatorios.example.ps1) no **Agendador de Tarefas do Windows** usando a variável `JAREINICIOU_API_KEY`.

---

## Segurança e Privacidade
- Nenhum comando externo no agente usa `shell=True`; entradas do arquivo de configuração são validadas por regex e limites numéricos.
- Todos os textos exibidos no relatório HTML offline passam por `html.escape`.
- Nenhuma linha de comando de processos ou conteúdo bruto de Event Log é coletada.
- Todos os exemplos e dados de `seed:demo` utilizam estações e unidades fictícias.

---

## Testes Automatizados
```bash
# Agente Python
cd agent && pytest -v

# Backend API (requer PostgreSQL configurado em TEST_DATABASE_URL)
cd backend && npm run lint && npm test

# Frontend
cd frontend && npm run lint && npm test && npm run build
```

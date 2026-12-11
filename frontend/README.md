# Frontend README

## AI Workload Guardrail Dashboard

A clean, minimal Next.js TypeScript dashboard for controlling AI workload budgets and security policies.

### Features

- **Real-time KPIs**: Today's spend, budget remaining, loop breakers, STS credentials
- **Live Audit Log**: Paginated, filterable event log with status badges
- **Policy Editor**: JSON/form editor for creating and updating policies
- **Zero Dependencies**: Uses only Tailwind CSS + Lucide icons

### Quick Start

```bash
# Install dependencies
npm install

# Set up environment
cp .env.local.example .env.local
# Edit .env.local with your API endpoint and key

# Run development server
npm run dev

# Navigate to http://localhost:3000
```

### Environment Variables

```bash
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_API_KEY=your-api-key-here
```

### Project Structure

```
src/
├── app/
│   ├── layout.tsx          Root layout
│   └── page.tsx            Main dashboard page
├── components/
│   ├── KPICards.tsx        KPI summary cards
│   ├── AuditLogTable.tsx   Paginated audit log
│   └── PolicyEditorModal.tsx  Policy editor
├── lib/
│   └── api.ts              API client
└── globals.css             Tailwind styles
```

### API Endpoints Used

- `GET /v1/admin/metrics/summary` - Fetch metrics
- `GET /v1/admin/audit-logs` - Fetch audit logs
- `GET /v1/admin/policies` - List policies
- `POST /v1/admin/policies` - Create policy
- `PATCH /v1/admin/policies/:id` - Update policy
- `DELETE /v1/admin/policies/:id` - Delete policy

### Build & Deploy

```bash
# Build for production
npm run build

# Start production server
npm start
```

Deploy to Vercel:
```bash
# Install Vercel CLI
npm i -g vercel

# Deploy
vercel
```

### Technology Stack

- **Framework**: Next.js 14 (App Router)
- **Language**: TypeScript
- **Styling**: Tailwind CSS
- **Icons**: Lucide React
- **HTTP Client**: Axios
- **Package Manager**: npm

### Design

- Minimal, clean UI
- Mobile-responsive
- Status badges for audit events
- Real-time refresh every 30 seconds
- Modal policy editor with JSON/form modes

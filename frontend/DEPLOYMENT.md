# Frontend Deployment Guide

## Development

### Prerequisites
- Node.js 16+ and npm

### Setup
```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

Visit: http://localhost:3000

## Production Build

```bash
npm run build
npm start
```

## Docker Deployment

### Build
```bash
docker build -t medsecure-frontend .
```

### Run Locally
```bash
docker run -p 3000:3000 \
  -e NEXT_PUBLIC_API_URL=http://localhost:8000 \
  medsecure-frontend
```

## Vercel Deployment (Recommended)

### 1. Push to GitHub
```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/username/medsecure.git
git push -u origin main
```

### 2. Deploy via Vercel
- Visit https://vercel.com/import
- Connect GitHub repository
- Set environment variables:
  - `NEXT_PUBLIC_API_URL` = Your backend API URL
  - `NEXT_PUBLIC_USER_EMAIL` = Your user email
- Deploy

## Azure App Service

### 1. Create App Service
```bash
az appservice plan create --name MedSecurePlan \
  --resource-group myResourceGroup --sku B1 --is-linux

az webapp create --resource-group myResourceGroup \
  --plan MedSecurePlan --name medsecure-frontend \
  --runtime "node|18-lts"
```

### 2. Deploy
```bash
az webapp deployment source config-zip \
  --resource-group myResourceGroup \
  --name medsecure-frontend \
  --src frontend.zip
```

## Environment Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `NEXT_PUBLIC_API_URL` | Backend API endpoint | `https://api.medsecure.com` |
| `NEXT_PUBLIC_USER_EMAIL` | User email for RBAC | `editor@example.com` |

## Monitoring

### Logs
```bash
npm run dev 2>&1 | tee app.log
```

### Error Tracking
- Add Sentry integration
- Monitor browser console errors
- Track API response times

## Performance

### Optimization
```bash
npm run build
# Check bundle size
npm run lint
```

### Caching
- Set Cache-Control headers
- CDN for static assets
- Browser caching policies

## Security

### Headers
- X-Content-Type-Options: nosniff
- X-Frame-Options: DENY
- Content-Security-Policy

### HTTPS
- Always use HTTPS in production
- SSL certificate via Let's Encrypt or cloud provider

## Scaling

- Use CDN for static assets
- Load balancer for multiple instances
- Container orchestration (Kubernetes)
- API Gateway for backend routing

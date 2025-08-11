# HubSpot Workflow Assistant - Complete Setup Guide

This guide walks you through setting up the HubSpot Workflow Assistant system step by step.

## 📋 Table of Contents

- [Prerequisites](#prerequisites)
- [Quick Start with Docker](#quick-start-with-docker)
- [Manual Installation](#manual-installation)
- [Configuration](#configuration)
- [Verification](#verification)
- [Troubleshooting](#troubleshooting)

## Prerequisites

### Required Services
- **Python 3.9+** for the main application
- **PostgreSQL 12+** for data persistence
- **n8n instance** for workflow execution
- **OpenAI API key** for LLM capabilities

### Optional Services
- **Redis** for caching (improves performance)
- **Nginx** for reverse proxy (production deployment)

### API Keys Required
- **OpenAI API Key** (required)
- **HubSpot API Key** (required for HubSpot integration)
- **n8n API Key** (optional, enables advanced features)
- **LangSmith API Key** (optional, for monitoring)

## Quick Start with Docker

The fastest way to get started is using Docker Compose:

### 1. Clone the Repository
```bash
git clone <repository-url>
cd Hubspot_Workflow_Assistant
```

### 2. Configure Environment Variables
```bash
# Copy the example environment file
cp .env.example .env

# Edit the configuration
nano .env
```

**Required variables to set in `.env`:**
```env
# LLM Configuration (REQUIRED)
OPENAI_API_KEY=sk-your-openai-api-key-here

# HubSpot Configuration (REQUIRED)
HUBSPOT_API_KEY=your-hubspot-api-key-here

# Optional but recommended
LANGSMITH_API_KEY=your-langsmith-api-key-here
N8N_API_KEY=your-n8n-api-key-here
```

### 3. Start All Services
```bash
# Start all services in background
docker-compose up -d

# Check service status
docker-compose ps

# View logs
docker-compose logs -f workflow-assistant
```

### 4. Verify Installation
```bash
# Check system health
curl http://localhost:8000/health

# Access services:
# - API: http://localhost:8000
# - n8n: http://localhost:5678
# - Database: localhost:5432
```

### 5. Test with Example
```bash
# Run example usage script
python examples/example_usage.py
```

## Manual Installation

For development or custom deployments:

### 1. Install Python Dependencies
```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\\Scripts\\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Set Up PostgreSQL
```bash
# Install PostgreSQL (Ubuntu/Debian)
sudo apt-get install postgresql postgresql-contrib

# Create database and user
sudo -u postgres psql
CREATE DATABASE hubspot_workflows;
CREATE USER workflow_user WITH ENCRYPTED PASSWORD 'workflow_pass';
GRANT ALL PRIVILEGES ON DATABASE hubspot_workflows TO workflow_user;
\\q

# Initialize database
psql -U workflow_user -d hubspot_workflows -f init.sql
```

### 3. Set Up n8n
```bash
# Install n8n globally
npm install -g n8n

# Start n8n
n8n start

# Or use Docker
docker run -it --rm \\
  --name n8n \\
  -p 5678:5678 \\
  -v ~/.n8n:/home/node/.n8n \\
  n8nio/n8n
```

### 4. Configure Environment
```bash
cp .env.example .env
# Edit .env with your configuration
```

### 5. Start the Application
```bash
python -m src.api.main
```

## Configuration

### Environment Variables Reference

| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `OPENAI_API_KEY` | Yes | OpenAI API key for LLM | `sk-...` |
| `HUBSPOT_API_KEY` | Yes | HubSpot API key | `pat-na1-...` |
| `DATABASE_URL` | Yes | PostgreSQL connection string | `postgresql://user:pass@localhost:5432/db` |
| `N8N_BASE_URL` | Yes | n8n instance URL | `http://localhost:5678` |
| `N8N_API_KEY` | No | n8n API key (enables deployment) | `n8n_api_key` |
| `LANGSMITH_API_KEY` | No | LangSmith for monitoring | `ls__...` |
| `API_HOST` | No | API server host | `0.0.0.0` |
| `API_PORT` | No | API server port | `8000` |
| `LOG_LEVEL` | No | Logging level | `INFO` |
| `DEBUG` | No | Enable debug mode | `True` |

### HubSpot API Configuration

1. Go to HubSpot App Settings
2. Navigate to Integrations > Private Apps
3. Create a new private app with these scopes:
   - `crm.objects.contacts.read`
   - `crm.objects.contacts.write`
   - `crm.objects.deals.read`
   - `crm.objects.deals.write`
   - `crm.objects.companies.read`
   - `crm.objects.companies.write`

### n8n Configuration

1. Access n8n at `http://localhost:5678`
2. Set up credentials for:
   - HubSpot (using your API key)
   - Slack (if using Slack integration)
   - Any other services you plan to use

3. Generate API key (if needed):
   - Go to Settings > API Keys
   - Create new API key
   - Add to your `.env` file

## Verification

### 1. Health Check
```bash
curl http://localhost:8000/health
```
Expected response:
```json
{
  "status": "healthy",
  "components": {
    "database": "healthy",
    "vector_store": "healthy",
    "api": "healthy"
  }
}
```

### 2. Test Workflow Generation
```bash
curl -X POST "http://localhost:8000/webhook/generate" \\
  -H "Content-Type: application/json" \\
  -d '{
    "problem_statement": "Test workflow: sync contact data to HubSpot"
  }'
```

### 3. Check System Analytics
```bash
curl http://localhost:8000/monitor/analytics
```

### 4. Verify n8n Integration
```bash
# Check n8n connectivity
curl http://localhost:5678/rest/active-workflows

# Or via the Assistant API
curl http://localhost:8000/metrics
```

## Troubleshooting

### Common Issues

#### 1. Database Connection Failed
**Error:** `psycopg2.OperationalError: could not connect to server`

**Solutions:**
- Check PostgreSQL is running: `sudo service postgresql status`
- Verify database URL in `.env`
- Test connection: `psql $DATABASE_URL`

#### 2. n8n Not Accessible
**Error:** `ConnectionError: Failed to connect to n8n`

**Solutions:**
- Check n8n is running: `curl http://localhost:5678/healthz`
- Verify `N8N_BASE_URL` in configuration
- Check firewall/network settings

#### 3. OpenAI API Errors
**Error:** `OpenAI API key invalid`

**Solutions:**
- Verify API key is correct and active
- Check billing status in OpenAI dashboard
- Ensure key has proper permissions

#### 4. HubSpot Integration Issues
**Error:** `HubSpot API authentication failed`

**Solutions:**
- Verify HubSpot API key is valid
- Check required scopes are granted
- Test API key: `curl -H "Authorization: Bearer $HUBSPOT_API_KEY" https://api.hubapi.com/crm/v3/objects/contacts`

#### 5. Vector Store Initialization Failed
**Error:** `ChromaDB initialization error`

**Solutions:**
- Check disk space for vector store directory
- Verify write permissions: `ls -la data/`
- Clear vector store: `rm -rf data/vector_store`

### Performance Optimization

#### 1. Database Performance
```sql
-- Check database performance
SELECT * FROM pg_stat_activity WHERE state = 'active';

-- Optimize with indexes (already in init.sql)
REINDEX DATABASE hubspot_workflows;
```

#### 2. Memory Usage
```bash
# Monitor memory usage
docker stats workflow-assistant

# Adjust memory limits in docker-compose.yml
services:
  workflow-assistant:
    deploy:
      resources:
        limits:
          memory: 2G
```

#### 3. API Response Times
```bash
# Monitor API performance
curl -w "@curl-format.txt" -o /dev/null -s "http://localhost:8000/health"
```

Create `curl-format.txt`:
```
     time_namelookup:  %{time_namelookup}s\\n
        time_connect:  %{time_connect}s\\n
     time_appconnect:  %{time_appconnect}s\\n
    time_pretransfer:  %{time_pretransfer}s\\n
       time_redirect:  %{time_redirect}s\\n
  time_starttransfer:  %{time_starttransfer}s\\n
                     ----------\\n
          time_total:  %{time_total}s\\n
```

### Logging and Monitoring

#### 1. Application Logs
```bash
# View real-time logs
docker-compose logs -f workflow-assistant

# Search logs
docker-compose logs workflow-assistant | grep ERROR

# Log rotation (production)
# Configure in docker-compose.yml:
services:
  workflow-assistant:
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
```

#### 2. Database Monitoring
```sql
-- Monitor database size
SELECT pg_size_pretty(pg_database_size('hubspot_workflows'));

-- Check table sizes
SELECT schemaname,tablename,attname,n_distinct,correlation 
FROM pg_stats WHERE tablename = 'mcp_contexts';

-- Monitor query performance
SELECT query, mean_time, calls 
FROM pg_stat_statements 
ORDER BY mean_time DESC LIMIT 10;
```

#### 3. System Monitoring
```bash
# System resources
htop
df -h
free -h

# Docker resource usage
docker system df
docker system prune
```

### Production Deployment

#### 1. Security Checklist
- [ ] Use strong passwords for database
- [ ] Enable SSL/TLS for all connections
- [ ] Restrict network access with firewall
- [ ] Use secrets management for API keys
- [ ] Enable audit logging
- [ ] Regular security updates

#### 2. Backup Strategy
```bash
# Database backup
pg_dump $DATABASE_URL > backup_$(date +%Y%m%d).sql

# Vector store backup
tar -czf vector_store_$(date +%Y%m%d).tar.gz data/vector_store/

# Automated backup script
#!/bin/bash
BACKUP_DIR="/backups"
DATE=$(date +%Y%m%d_%H%M%S)
pg_dump $DATABASE_URL > $BACKUP_DIR/db_backup_$DATE.sql
tar -czf $BACKUP_DIR/vector_backup_$DATE.tar.gz data/vector_store/
# Keep only last 7 days
find $BACKUP_DIR -name "*.sql" -mtime +7 -delete
find $BACKUP_DIR -name "*.tar.gz" -mtime +7 -delete
```

#### 3. Load Balancing
```yaml
# docker-compose.production.yml
version: '3.8'
services:
  workflow-assistant:
    deploy:
      replicas: 3
    environment:
      - WORKERS=4
      
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/load-balancer.conf:/etc/nginx/nginx.conf
```

## Getting Help

### Documentation
- **API Documentation**: http://localhost:8000/docs
- **Examples**: See `examples/` directory
- **Architecture**: See README.md

### Support Channels
- **GitHub Issues**: Report bugs and feature requests
- **GitHub Discussions**: Community support and questions
- **Email Support**: support@hubspot-workflow-assistant.com

### Debugging Tips
1. Start with health checks
2. Check logs for specific error messages  
3. Test components in isolation
4. Use the example scripts to verify functionality
5. Check network connectivity between services

---

**🎉 You're ready to build autonomous HubSpot workflows!**

Once everything is set up, try the examples in `examples/example_usage.py` to see the system in action.
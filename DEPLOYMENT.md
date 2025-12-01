# AWS Deployment Guide

These steps target a single-container Flask deployment on **AWS Elastic Beanstalk**. The same artifacts (`requirements.txt`, `Procfile`, `wsgi.py`) also work for App Runner or any other service that expects a WSGI entry point.

## 1. Prerequisites
- AWS account with IAM user that can create Elastic Beanstalk environments, EC2 instances, S3 buckets, and optionally RDS databases.
- Local tooling: `python3` (3.10+), `pip`, `virtualenv`, AWS CLI, and EB CLI (`pip install awsebcli`).
- An initialized database file. You can create one locally by running `sqlite3 inventory.db < schema.sql` from the project root, then seeding your starting data.

## 2. Project Layout
```
ADT_Project/
├── app.py            # Flask app entry
├── dashboard.py
├── inventory_crud.py
├── wsgi.py           # Production entry (exports `application`)
├── Procfile          # Elastic Beanstalk/App Runner start command
├── requirements.txt  # Production dependencies
├── templates/
└── static/
```
Keep `inventory.db` in the same directory when zipping/deploying so the default `DB_PATH` points to the correct file. For production-grade persistence, move the schema into a managed database (RDS) and set the `DB_PATH` (or a new DSN) via environment variables.

## 3. Local Verification
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export FLASK_APP=app.py
export DB_PATH=inventory.db  # optional; defaults to this path
flask run
```
Confirm that templates, dashboard, and CRUD flows work before deploying.

## 4. Configure Elastic Beanstalk
```bash
eb init -p python-3.11 adt-inventory-app
eb create adt-inventory-env
```
- `eb init` creates the EB application and configures AWS credentials/region.
- `eb create` provisions an environment (EC2 + load balancer). The platform automatically uses `Procfile` to run `gunicorn wsgi:application`.

### Environment Variables & Files
1. Upload `inventory.db` with the application bundle or switch to an RDS database and update the code to read a connection string.
2. Set `DB_PATH` if the SQLite file lives someplace else (EB Console → Configuration → Software → Environment properties).

### Static Files
Elastic Beanstalk serves `/static` automatically for Python environments. The templates already reference `url_for('static', ...)`, so no extra work is needed.

## 5. Deploy
```bash
eb deploy
eb open  # opens the environment URL
```
Every time you modify the code or database seed, rerun `eb deploy`.

## 6. Monitoring & Scaling
- Use the EB console to monitor health, logs, and auto-scaling.
- For persistence beyond a single instance, migrate from SQLite to RDS (PostgreSQL/MySQL) and update `inventory_crud.py` to use SQLAlchemy or native drivers.
- Consider moving large CSV files to S3; only keep what the app needs at runtime.

## 7. Alternatives
- **AWS App Runner**: Build a container (using `gunicorn wsgi:application`) and let App Runner handle scaling.
- **AWS Lightsail Containers** or **ECS/Fargate**: For more control or if you need VPC database connectivity.

For any option, the important files are the same: `requirements.txt`, `Procfile`, and `wsgi.py`.

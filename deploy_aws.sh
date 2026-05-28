#!/bin/bash
# ============================================
# AWS Elastic Beanstalk Deploy Script
# ============================================
# Requirements:
#   - aws-cli installed & configured
#   - docker installed
#   - eb-cli installed (pip install awsebcli)
#
# Usage:
#   chmod +x deploy_aws.sh
#   ./deploy_aws.sh
# ============================================

set -e

APP_NAME="world-football-api"
ENV_NAME="world-football-api-prod"
REGION="us-east-1"
PLATFORM="Docker"
S3_BUCKET="elasticbeanstalk-$REGION-$(aws sts get-caller-identity --query Account --output text 2>/dev/null || echo '000000000000')"

echo "==> Initializing Elastic Beanstalk..."
eb init $APP_NAME --platform "$PLATFORM" --region $REGION

echo "==> Creating environment..."
eb create $ENV_NAME \
  --single \
  --instance-type t3a.micro \
  --keyname "$APP_NAME-key" \
  --envvars API_KEY=your-secret-key-here,REDIS_ENABLED=false

echo "==> Deploying..."
eb deploy

echo ""
echo "==> Done! Your API is live at:"
eb status | grep "CNAME"

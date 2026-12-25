################################################################################
# terraform/variables.tf
################################################################################

variable "aws_region" {
  description = "AWS region for all resources"
  type        = string
  default     = "ap-south-1"
}

variable "environment" {
  description = "Deployment environment (development | staging | production)"
  type        = string
  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "Must be development, staging, or production."
  }
}

variable "project_name" {
  type    = string
  default = "varanbook"
}

################################################################################
# Zoho Catalyst Data Store (read by scripts/deploy.ps1)
################################################################################
variable "zoho_client_id" {
  type    = string
  default = ""
}

variable "zoho_client_secret" {
  type      = string
  default   = ""
  sensitive = true
}

variable "zoho_refresh_token" {
  type      = string
  default   = ""
  sensitive = true
}

variable "catalyst_project_id" {
  description = "The live Catalyst project, in the India data centre"
  type        = string
  default     = ""
}

################################################################################
# Lightsail Container Service
################################################################################
variable "lightsail_power" {
  description = "Lightsail power level: nano=$7/mo, micro=$10, small=$25, medium=$50"
  type        = string
  default     = "micro"
}

variable "lightsail_scale" {
  description = "Number of compute nodes. Keep 1: each node also runs the regular jobs, so 2 would do them twice"
  type        = number
  default     = 1
}

################################################################################
# App secrets
################################################################################
variable "app_secret_key" {
  description = "JWT secret key (min 32 chars). Generate: python -c \"import secrets; print(secrets.token_hex(32))\""
  type        = string
  sensitive   = true
}

################################################################################
# S3 / CORS
################################################################################
variable "cors_origins" {
  description = "Allowed CORS origins for the media bucket and API"
  type        = list(string)
  default     = ["http://localhost:5173"]
}

################################################################################
# Frontend (S3 + CloudFront)
################################################################################
variable "frontend_custom_domain" {
  description = "Optional custom domain (e.g. app.varanbook.in). Leave empty for *.cloudfront.net."
  type        = string
  default     = ""
}

variable "frontend_acm_cert_arn" {
  description = "ACM cert ARN in us-east-1 for the custom frontend domain."
  type        = string
  default     = ""
}

variable "cloudfront_price_class" {
  type    = string
  default = "PriceClass_All"
}

################################################################################
# SMTP / SES
################################################################################
variable "smtp_host" {
  type    = string
  default = ""
}

variable "smtp_port" {
  type    = number
  default = 587
}

variable "smtp_username" {
  type      = string
  default   = ""
  sensitive = true
}

variable "smtp_password" {
  type      = string
  default   = ""
  sensitive = true
}

variable "smtp_from" {
  type    = string
  default = "noreply@varanbook.in"
}

################################################################################
# Push notification Lambda (FCM) – optional
################################################################################
variable "enable_push_notifications" {
  description = "Deploy the FCM push-notification Lambda. Requires lambda_zip_path to exist."
  type        = bool
  default     = false
}

variable "lambda_zip_path" {
  type    = string
  default = "lambda/notification_handler.zip"
}

variable "firebase_creds_secret_arn" {
  type    = string
  default = ""
}

################################################################################
# Custom Domain (Route 53 + ACM + CloudFront)
################################################################################
variable "domain_name" {
  description = "Root domain registered in Route 53 (e.g. varanbook.in). Leave empty to skip custom domain setup."
  type        = string
  default     = ""
}

################################################################################
# Phone sign-in (read by scripts/deploy.ps1)
################################################################################
variable "firebase_otp_enabled" {
  description = "Verify phone codes with Firebase; required in production"
  type        = bool
  default     = false
}

variable "firebase_service_account_file" {
  description = "Path to the Firebase service account key, kept outside the repository"
  type        = string
  default     = ""
}

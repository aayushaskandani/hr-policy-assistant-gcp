# Optional Terraform skeleton for provisioning HR Policy RAG GCP infrastructure.
terraform {
  required_version = ">= 1.6"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

variable "project_id" {
  type = string
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "service_name" {
  type    = string
  default = "hr-policy-assistant"
}

provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_artifact_registry_repository" "repo" {
  location      = var.region
  repository_id = "hr-policy-rag"
  format        = "DOCKER"
  description   = "Container images for HR Policy RAG Assistant"
}

resource "google_service_account" "runner" {
  account_id   = "hr-rag-runner"
  display_name = "HR Policy RAG Cloud Run Runtime SA"
}

locals {
  secret_ids = [
    "gemini-api-key",
    "hr-rag-session-secret",
    "google-oauth-client-id",
    "google-oauth-client-secret",
    "jina-api-key",
    "qdrant-api-key",
  ]
}

resource "google_secret_manager_secret" "secrets" {
  for_each  = toset(local.secret_ids)
  secret_id = each.value
  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_iam_member" "runner_access" {
  for_each  = google_secret_manager_secret.secrets
  secret_id = each.value.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.runner.email}"
}

resource "google_storage_bucket" "policies" {
  name                        = "${var.project_id}-hr-policies"
  location                    = var.region
  uniform_bucket_level_access = true
  versioning {
    enabled = true
  }
}

resource "google_storage_bucket_iam_member" "policies_reader" {
  bucket = google_storage_bucket.policies.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.runner.email}"
}

resource "google_project_iam_member" "vertex_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.runner.email}"
}

output "service_account_email" {
  value = google_service_account.runner.email
}

output "policies_bucket" {
  value = google_storage_bucket.policies.name
}

output "artifact_registry" {
  value = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.repo.repository_id}"
}

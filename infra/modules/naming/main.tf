# Names and tags for every resource, from one place (ADR 0008). Pure logic: no resources.
# Pattern: <type>-<project>-<workload>-<location>[-<suffix>], following the Cloud Adoption
# Framework abbreviations. Globally unique names (registry, Key Vault, Postgres, IoT Hub) get
# the platform's random suffix.

locals {
  base       = "${var.project}-${var.workload}-${var.location_short}"
  alnum_base = replace("${var.project}${var.workload}${var.location_short}", "-", "")
  sfx        = var.suffix == "" ? "" : "-${var.suffix}"

  # Key Vault names are limited to 24 characters, so the workload is shortened there.
  kv_workload = lookup({ platform = "plat", staging = "stg", prod = "prd" }, var.workload, substr(var.workload, 0, 4))

  names = {
    resource_group             = "rg-${local.base}"
    log_analytics              = "log-${local.base}"
    application_insights       = "appi-${local.base}"
    container_registry         = substr("acr${local.alnum_base}${var.suffix}", 0, 50)
    container_apps_environment = "cae-${local.base}"
    container_app              = "ca-${var.project}-api-${var.workload}"
    static_web_app             = "stapp-${var.project}-web-${var.workload}"
    postgres_server            = "psql-${local.base}${local.sfx}"
    key_vault                  = substr("kv-${var.project}-${local.kv_workload}-${var.location_short}${local.sfx}", 0, 24)
    iot_hub                    = "iot-${local.base}${local.sfx}"
    user_assigned_identity     = "id-${var.project}-api-${var.workload}"
    github_app                 = "sp-${var.project}-github-${var.workload}"
    budget                     = "budget-${var.project}-monthly"
  }

  tags = merge({
    project     = var.project
    environment = var.workload
    managed-by  = "terraform"
    repository  = "github.com/Wehia-TK/smart-city"
  }, var.extra_tags)
}

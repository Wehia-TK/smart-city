variable "project" {
  description = "Short project code."
  type        = string
}

variable "environment" {
  description = "staging or prod."
  type        = string

  validation {
    condition     = contains(["staging", "prod"], var.environment)
    error_message = "environment must be staging or prod."
  }
}

variable "location_short" {
  description = "Short region code used in names."
  type        = string
}

variable "suffix" {
  description = "Platform-wide random suffix."
  type        = string
}

variable "resource_group_name" {
  description = "The environment's resource group (created by the platform root)."
  type        = string
}

variable "container_apps_environment_id" {
  description = "Shared Container Apps environment."
  type        = string
}

variable "container_registry_login_server" {
  description = "Registry host name the API image is pulled from."
  type        = string

  validation {
    condition     = endswith(var.container_registry_login_server, ".azurecr.io")
    error_message = "container_registry_login_server must be an Azure Container Registry host name."
  }
}

variable "api_identity_id" {
  description = "Resource ID of the API's user-assigned identity."
  type        = string

  validation {
    condition     = can(regex("(?i)/providers/Microsoft.ManagedIdentity/userAssignedIdentities/", var.api_identity_id))
    error_message = "api_identity_id must be a user-assigned identity resource ID."
  }
}

variable "key_vault_id" {
  description = "The environment's Key Vault."
  type        = string
}

variable "postgres_fqdn" {
  description = "Host name of the shared PostgreSQL server."
  type        = string

  validation {
    condition     = endswith(var.postgres_fqdn, ".postgres.database.azure.com")
    error_message = "postgres_fqdn must be an Azure Database for PostgreSQL host name."
  }
}

variable "iot_hub_connection_string" {
  description = "IoT Hub service-policy connection string (direct methods only)."
  type        = string
  sensitive   = true

  validation {
    condition     = can(regex("^HostName=[^;]+;SharedAccessKeyName=[^;]+;SharedAccessKey=[^;]+$", var.iot_hub_connection_string))
    error_message = "iot_hub_connection_string must be an IoT Hub connection string."
  }
}

variable "iot_events_topic_name" {
  description = "Event Grid system topic of the IoT Hub."
  type        = string
}

variable "platform_resource_group_name" {
  description = "Resource group of the shared platform (holds the Event Grid system topic)."
  type        = string
}

variable "api_image" {
  description = "Image for the first deployment, e.g. <registry>/smart-compound-api:<tree-sha>. Later images are rolled out by the pipeline."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9.-]+\\.azurecr\\.io/[a-z0-9._/-]+(:[A-Za-z0-9._-]+|@sha256:[a-f0-9]{64})$", var.api_image))
    error_message = "api_image must be an image in the project's Azure Container Registry, with a tag or digest."
  }
}

variable "min_replicas" {
  description = "Minimum replicas: 0 lets the app scale to zero (staging); 1 keeps the gate responsive (production)."
  type        = number

  validation {
    condition     = var.min_replicas >= 0 && var.min_replicas <= 2
    error_message = "min_replicas must be 0, 1 or 2."
  }
}

variable "max_replicas" {
  description = "Maximum replicas."
  type        = number
  default     = 2

  validation {
    condition     = var.max_replicas >= 1 && var.max_replicas <= 5
    error_message = "max_replicas must be between 1 and 5."
  }
}

variable "cpu" {
  description = "vCPU per replica."
  type        = number
  default     = 0.25

  validation {
    condition     = contains([0.25, 0.5, 0.75, 1], var.cpu)
    error_message = "cpu must be 0.25, 0.5, 0.75 or 1."
  }
}

variable "memory" {
  description = "Memory per replica; must be twice the vCPU in Gi on the consumption plan."
  type        = string
  default     = "0.5Gi"

  validation {
    condition     = contains(["0.5Gi", "1Gi", "1.5Gi", "2Gi"], var.memory)
    error_message = "memory must be 0.5Gi, 1Gi, 1.5Gi or 2Gi."
  }
}

variable "static_web_app_location" {
  description = "Region of the Static Web App's management plane (content is served globally)."
  type        = string
  default     = "westeurope"

  validation {
    condition     = contains(["westeurope", "eastus2", "centralus", "westus2", "eastasia"], var.static_web_app_location)
    error_message = "static_web_app_location must be a region that offers Static Web Apps."
  }
}

variable "extra_cors_origins" {
  description = "Web origins allowed to call the API besides the environment's own Static Web App."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for o in var.extra_cors_origins : can(regex("^https://[a-z0-9.-]+(:[0-9]+)?$", o))])
    error_message = "extra_cors_origins must be https:// origins without a path."
  }
}

variable "secret_expiration_date" {
  description = "Expiry of the stored secrets (RFC 3339); a reminder to rotate them."
  type        = string
  default     = "2027-12-31T00:00:00Z"
}

variable "extra_tags" {
  description = "Tags added to the standard set."
  type        = map(string)
  default     = {}
}

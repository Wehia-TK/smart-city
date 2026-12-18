variable "project" {
  description = "Short project code."
  type        = string
  default     = "sc"
}

variable "environment" {
  description = "staging or prod; must match the folder."
  type        = string

  validation {
    condition     = contains(["staging", "prod"], var.environment)
    error_message = "environment must be staging or prod."
  }
}

variable "state_resource_group_name" {
  description = "Resource group of the Terraform state storage."
  type        = string
}

variable "state_storage_account_name" {
  description = "Terraform state storage account."
  type        = string
}

variable "api_image" {
  description = "API image for the first deployment (the pipeline rolls out later ones)."
  type        = string
}

variable "min_replicas" {
  description = "Minimum API replicas."
  type        = number
}

variable "max_replicas" {
  description = "Maximum API replicas."
  type        = number
  default     = 2
}

variable "extra_cors_origins" {
  description = "Extra web origins allowed to call the API."
  type        = list(string)
  default     = []
}

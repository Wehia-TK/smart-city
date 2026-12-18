variable "display_name" {
  description = "Display name of the Entra ID application."
  type        = string
}

variable "github_repository" {
  description = "owner/name of the GitHub repository allowed to use this identity."
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$", var.github_repository))
    error_message = "github_repository must look like owner/name."
  }
}

variable "github_environment" {
  description = "GitHub environment whose jobs may use this identity. Case-sensitive: it must match the environment's name in GitHub exactly."
  type        = string

  validation {
    condition     = contains(["staging", "Production"], var.github_environment)
    error_message = "github_environment must be staging or Production (the names used in GitHub)."
  }
}

variable "role_assignments" {
  description = "Azure roles to grant, keyed by a stable label (keys must be known at plan time; scopes may not be): role name and scope (resource ID)."
  type = map(object({
    role  = string
    scope = string
  }))
  default = {}

  validation {
    condition     = alltrue([for a in values(var.role_assignments) : startswith(a.scope, "/subscriptions/")])
    error_message = "Every scope must be a resource ID starting with /subscriptions/."
  }

  validation {
    condition     = alltrue([for a in values(var.role_assignments) : !contains(["Owner", "User Access Administrator", "Role Based Access Control Administrator"], a.role)])
    error_message = "Pipeline identities may not get roles that can grant access to others."
  }
}

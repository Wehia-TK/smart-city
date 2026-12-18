variable "domain_name" {
  description = "Domain the zone serves, for example smartcompound.example."
  type        = string

  validation {
    condition     = can(regex("^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\\.)+[a-z]{2,}$", var.domain_name))
    error_message = "domain_name must be a lowercase domain name such as example.com."
  }
}

variable "resource_group_name" {
  description = "Resource group to create the zone in."
  type        = string
}

variable "tags" {
  description = "Tags for the zone."
  type        = map(string)
  default     = {}
}

# IoT Hub for the ESP32 nodes (ADR 0007). Free tier: 8,000 messages a day, one per subscription,
# shared by staging and production with environment-prefixed device ids. Message routing to
# Event Grid and device identities are added in phase 7.

resource "azurerm_iothub" "this" {
  name                          = var.name
  resource_group_name           = var.resource_group_name
  location                      = var.location
  local_authentication_enabled  = true # devices authenticate with per-device SAS keys
  public_network_access_enabled = true
  min_tls_version               = "1.2"
  tags                          = var.tags

  sku {
    name     = var.sku_name
    capacity = 1
  }

  cloud_to_device {
    max_delivery_count = 10
    default_ttl        = "PT1H"
  }
}

# Used by the API to call direct methods on the nodes; nothing else.
resource "azurerm_iothub_shared_access_policy" "service" {
  name                = "api-service"
  resource_group_name = var.resource_group_name
  iothub_name         = azurerm_iothub.this.name
  service_connect     = true
}

# The hub's events (telemetry, connected, disconnected) for Event Grid. One system topic per hub;
# each environment subscribes to it with a filter on its own device id prefix.
resource "azurerm_eventgrid_system_topic" "this" {
  name                = "${var.name}-events"
  resource_group_name = var.resource_group_name
  location            = var.location
  source_resource_id  = azurerm_iothub.this.id
  topic_type          = "Microsoft.Devices.IoTHubs"
  tags                = var.tags
}

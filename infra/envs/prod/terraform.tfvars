# Production: one replica always on, so the gate answers immediately during demos.
# api_image is passed by the pipeline (or -var for the first apply).
environment                = "prod"
state_resource_group_name  = "rg-sc-tfstate-neu"
state_storage_account_name = "stsctfstate7df3cce7"
min_replicas               = 1
max_replicas               = 2

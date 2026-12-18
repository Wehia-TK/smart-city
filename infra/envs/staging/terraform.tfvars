# Staging: scales to zero when idle. api_image is passed by the pipeline (or -var for the first apply).
environment                = "staging"
state_resource_group_name  = "rg-sc-tfstate-neu"
state_storage_account_name = "stsctfstate7df3cce7"
min_replicas               = 0
max_replicas               = 2

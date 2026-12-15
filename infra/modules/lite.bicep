targetScope = 'subscription'

@description('Short lab prefix supplied by the guarded controller.')
param prefix string

@description('Stable lab suffix supplied by the guarded controller.')
param suffix string

@description('Region after service availability and quota review.')
param location string

@description('Nonoverlapping community address space.')
param addressSpace string

@description('Ownership and pinned-source tags.')
param tags object

var governedServices = [
  'AKS'
  'AppService'
  'ContainerRegistry'
  'CosmosDB'
  'KeyVault'
  'MicrosoftSQL'
  'Monitoring'
  'PostgreSQL'
  'ServiceBus'
  'Storage'
  'AzureFirewalls'
  'Insights'
  'Logic'
  'PrivateDNSZones'
  'DataConnectors'
]

resource communityGroup 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: 'rg-${prefix}-community-${suffix}'
  location: location
  tags: tags
}

resource enclaveGroup 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: 'rg-${prefix}-enclave-${suffix}'
  location: location
  tags: tags
}

module community '../../.cache/azure-enclave/quickstart-templates/modules/community.bicep' = {
  name: 'cmt-${prefix}-com-${suffix}'
  scope: communityGroup
  params: {
    communityName: 'cmt-${prefix}-com-${suffix}'
    addressSpace: addressSpace
    location: location
    tags: tags
    governedServiceList: [for service in governedServices: {
      serviceId: service
      option: service == 'Monitoring' ? 'NotApplicable' : 'Allow'
      enforcement: 'Enabled'
      policyAction: 'Enforce'
    }]
  }
}

module enclave './lite-enclave.bicep' = {
  name: 've-${prefix}-app-${suffix}'
  scope: enclaveGroup
  params: {
    enclaveName: 've-${prefix}-app-${suffix}'
    communityResourceId: community.outputs.resourceId
    location: location
    tags: tags
    workloadName: 'wl-${prefix}-app-${suffix}'
    workloadResourceGroupName: 'rg-${prefix}-workload-${suffix}'
  }
}

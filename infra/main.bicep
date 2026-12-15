targetScope = 'subscription'

@description('Lite disables optional Bastion and sample connectivity; Light preserves the single-enclave quickstart; Full is the eight-enclave reference. None is free.')
@allowed(['lite', 'light', 'full'])
param profile string = 'light'

@description('Short lowercase prefix for a new disposable lab.')
@minLength(2)
@maxLength(5)
param prefix string = 'js'

@description('Short lowercase suffix; keep it unchanged for the lab lifecycle.')
@minLength(2)
@maxLength(6)
param suffix string = 'learn'

@description('Region after checking current service availability and quotas.')
param location string = 'centralus'

@description('Community address range; review overlap before deployment.')
param addressSpace string = '10.0.0.0/16'

@description('Opaque ownership marker generated locally by the lab controller.')
param labId string

var tags = {
  project: 'Azure-Enclave-Jumpstart'
  environment: 'learning'
  enclaveJumpstartId: labId
  sourceCommit: '0e8359bc8cca33109cfd1cbb82c2e42542d40dee'
}

var fullGroup = 'rg-${prefix}-full-${suffix}'
var lightCommunityGroup = 'rg-${prefix}-community-${suffix}'
var lightEnclaveGroup = 'rg-${prefix}-enclave-${suffix}'

resource fullControl 'Microsoft.Resources/resourceGroups@2024-03-01' = if (profile == 'full') {
  name: fullGroup
  location: location
  tags: tags
}

module full '../.cache/azure-enclave/quickstart-templates/azure-enclave-demo-env.bicep' = if (profile == 'full') {
  name: 'enclave-full-reference'
  scope: fullControl
  params: {
    communityName: 'cmt-${prefix}-${suffix}'
    enclaveNamePrefix: 've-${prefix}-${suffix}'
    uniqueNumber: '1'
    addressSpace: addressSpace
    networkSize: 'small'
    transitOptionType: 'Gateway'
    transitHubName: 'th-external'
    scaleUnits: 2
    location: location
    enableTelemetry: false
    maintenanceModeConfig: {
      mode: 'Off'
      justification: 'Off'
      principals: []
    }
  }
}

module light '../.cache/azure-enclave/quickstart-templates/deploy-azure-enclave.bicep' = if (profile == 'light') {
  name: 'enclave-light-reference'
  params: {
    prefix: prefix
    suffix: suffix
    location: location
    communityResourceGroupName: lightCommunityGroup
    enclave1ResourceGroupName: lightEnclaveGroup
    communityAddressSpace: addressSpace
    enclaveName: 've-${prefix}-app-${suffix}'
    enclaveLabel: 'app'
    networkSize: 'small'
    deployWorkload: true
    workloadName: 'wl-${prefix}-app-${suffix}'
    workloadResourceGroupName: 'rg-${prefix}-workload-${suffix}'
    appendUniqueNameSuffix: false
    deployTransitHub: false
    tags: tags
  }
}

module lite './modules/lite.bicep' = if (profile == 'lite') {
  name: 'enclave-lite-local'
  params: {
    prefix: prefix
    suffix: suffix
    location: location
    addressSpace: addressSpace
    tags: tags
  }
}

output controlResourceGroups array = profile == 'full' ? [fullGroup] : [lightCommunityGroup, lightEnclaveGroup]
output communityName string = profile == 'full' ? 'cmt-${prefix}-${suffix}-1' : 'cmt-${prefix}-com-${suffix}'
output learningProfile string = profile

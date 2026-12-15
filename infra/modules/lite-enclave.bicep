// Copyright (c) Microsoft Corporation. Licensed under the MIT License; see ../../LICENSE.
// Local adaptation of Azure/enclave's enclave module at the repository pin.
// The upstream module does not expose the API's optional Bastion switch.
targetScope = 'resourceGroup'

@description('Name of the single disposable enclave.')
param enclaveName string

@description('Resource ID of this lab community.')
param communityResourceId string

@description('Region after service availability and quota review.')
param location string

@description('Ownership and pinned-source tags.')
param tags object

@description('Name of the empty logical workload.')
param workloadName string

@description('New empty group associated with the workload by the service.')
param workloadResourceGroupName string

resource enclave 'Microsoft.Mission/virtualEnclaves@2026-04-01' = {
  name: enclaveName
  location: location
  tags: tags
  properties: {
    communityResourceId: communityResourceId
    bastionEnabled: false
    enclaveVirtualNetwork: {
      networkSize: 'small'
      subnetConfigurations: [
        {
          subnetName: 'appSubnet'
          networkPrefixSize: 26
        }
      ]
    }
    maintenanceModeConfiguration: {
      mode: 'Off'
      justification: 'Off'
      principals: []
    }
    approvalSettings: {
      connectionCreation: {
        approvalPolicy: 'NotRequired'
        mandatoryApprovers: []
        minimumApproversRequired: 0
      }
      connectionUpdate: {
        approvalPolicy: 'NotRequired'
        mandatoryApprovers: []
        minimumApproversRequired: 0
      }
      enclaveEndpointUpdate: {
        approvalPolicy: 'NotRequired'
        mandatoryApprovers: []
        minimumApproversRequired: 0
      }
      enclaveMaintenanceMode: {
        approvalPolicy: 'NotRequired'
        mandatoryApprovers: []
        minimumApproversRequired: 0
      }
    }
  }
}

resource workload 'Microsoft.Mission/virtualEnclaves/workloads@2026-04-01' = {
  parent: enclave
  name: workloadName
  location: location
  tags: tags
  properties: {
    resourceGroupCollection: [
      '${subscription().id}/resourceGroups/${workloadResourceGroupName}'
    ]
  }
}

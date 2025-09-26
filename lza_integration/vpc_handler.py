# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

from utils import load_yaml, save_yaml
from defaults_handler import VpcBuilder
from typing import Dict, Any, Optional, List
import logging
import ipaddress

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

VPC_DEFAULT_TARGET_KEY = "vpcs"
VPC_REQUIRED_PROPS = {
    'AccountName', 'Region', 'ApplicationType', 
    'ApplicationHA', 'VPCCIDR', 'CostCenter', 
    'Environment', 'BusinessUnit', 'AccountType'
}

class VpcError(Exception):
    """Base exception for VPC operations"""
    pass



class VpcManager:
    """Manages VPC operations"""
    
    def __init__(self, target_key: str = VPC_DEFAULT_TARGET_KEY):
        self.target_key = target_key

    def _validate_vpc(self, vpc_props: Dict[str, Any]) -> None:
        """Validate VPC data"""
        # Check required fields
        missing_fields = VPC_REQUIRED_PROPS - set(vpc_props.keys())
        if missing_fields:
            raise VpcError(f"Missing required fields: {missing_fields}")

        # Validate CIDR block
        if 'VPCCIDR' in vpc_props:
            self._validate_cidr(vpc_props['VPCCIDR'])
            
        # Validate AccountType
        if vpc_props.get('AccountType') not in ["nonprod", "prod", "shared"]:
            raise VpcError(f"Invalid AccountType: {vpc_props.get('AccountType')}")

        # Validate HA value
        if vpc_props.get('ApplicationHA') not in ["SingleAZ", "MultiAZ"]:
            raise VpcError(f"Invalid ApplicationHA value: {vpc_props.get('ApplicationHA')}")

        # Validate Application Type
        if vpc_props.get('ApplicationType') not in ["External", "Internal"]:
            raise VpcError(f"Invalid ApplicationType: {vpc_props.get('ApplicationType')}")

        # Validate ThirdAZ value if present
        if 'ThirdAZ' in vpc_props:
            if vpc_props['ThirdAZ'].lower() not in ['yes', 'no']:
                raise VpcError(f"Invalid ThirdAZ value: {vpc_props['ThirdAZ']}")

        # Validate Region format (optional)
        valid_regions = ['eu-west-2']  # Add more as needed
        if vpc_props.get('Region') not in valid_regions:
            raise VpcError(f"Invalid Region: {vpc_props.get('Region')}")

    def _validate_cidr(self, cidr: str) -> None:
        """Validate CIDR block format"""
        try:
            network = ipaddress.ip_network(cidr)
            # Optional: Add additional CIDR validations
            if network.prefixlen < 16 or network.prefixlen > 28:
                raise VpcError(f"CIDR block must have prefix length between 16 and 28")
        except ValueError as e:
            raise VpcError(f"Invalid CIDR block '{cidr}': {str(e)}")

    def _validate_uniqueness(self, existing_vpcs: list, vpc_props: Dict[str, Any]) -> None:
        """Validate VPC uniqueness"""
        vpc_name = f"{vpc_props['AccountName']}"
        for existing in existing_vpcs:
            if existing['name'] == vpc_name:
                raise VpcError(f"VPC name '{vpc_name}' already exists")
            
            # Check for CIDR overlap
            if 'VPCCIDR' in vpc_props and 'cidrBlock' in existing:
                if self._check_cidr_overlap(vpc_props['VPCCIDR'], existing['cidrBlock']):
                    raise VpcError(f"CIDR block '{vpc_props['VPCCIDR']}' overlaps with existing VPC")
    
    
    def _check_cidr_overlap(self, cidr1: str, cidr2: str) -> bool:
        """Check if two CIDR blocks overlap"""
        
        net1 = ipaddress.ip_network(cidr1)
        net2 = ipaddress.ip_network(cidr2)
        return net1.overlaps(net2)

    def _validate_structure(self, data: Dict[str, Any]) -> None:
        """Validate data structure"""
        if self.target_key not in data:
            raise VpcError(f"'{self.target_key}' not found in data")
        if not isinstance(data[self.target_key], list):
            raise VpcError(f"'{self.target_key}' must be a list")

    def process_vpc_update(self, event: Dict[str, Any], file_path: str) -> Dict[str, str]:
        """Process VPC update"""
        try:
            vpc_props = event
            
            # Validate VPC properties
            self._validate_vpc(vpc_props)

            # Load and validate existing data
            data = load_yaml(file_path)
            self._validate_structure(data)
            self._validate_uniqueness(data[self.target_key], vpc_props)
            
            vpc = VpcBuilder(event)
            vpc_config = vpc.build()

            # Update and save
            data[self.target_key].append(vpc_config)
            logger.info("Generated VPC Details: %s", data)
            save_yaml(file_path, data)

            logger.info("Successfully updated Account with new VPC: %s", vpc_config['name'])
            return {
                'Message': 'Successfully updated VPC in YAML',
                'VPCName': vpc_config['name'],
                'Account': vpc_props['AccountName'],
                'Region': vpc_props['Region']
            }

        except Exception as e:
            logger.warning("VPC update failed: %s", e)
            raise VpcError(f"VPC update failed: {e}")
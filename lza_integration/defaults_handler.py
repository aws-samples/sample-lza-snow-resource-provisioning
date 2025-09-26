# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

from dataclasses import dataclass, field, asdict
from typing import Dict, List, Any, Optional
from ipaddress import ip_network, IPv4Address
from ruamel.yaml import YAML
import sys

   
@dataclass
class Route:
    name: str
    destination: Optional[str] = None
    type: str = ""
    target: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert Route to dictionary, excluding None values"""
        return {k: v for k, v in asdict(self).items() if v is not None}

@dataclass
class RouteTable:
    name: str
    routes: List[Route] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert RouteTable to dictionary"""
        return {
            "name": self.name,
            "routes": [route.to_dict() for route in self.routes]
        }

@dataclass
class Subnet:
    name: str
    availability_zone: str
    route_table: str
    ipv4_cidr_block: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert Subnet to dictionary"""
        return {
            "name": self.name,
            "availabilityZone": self.availability_zone,
            "routeTable": self.route_table,
            "ipv4CidrBlock": self.ipv4_cidr_block
        }

@dataclass
class TransitGatewayAttachment:
    name: str
    transit_gateway: Dict[str, str]
    route_table_associations: List[str]
    route_table_propagations: List[str]
    subnets: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert TransitGatewayAttachment to dictionary"""
        return {
            "name": self.name,
            "transitGateway": self.transit_gateway,
            "routeTableAssociations": self.route_table_associations,
            "routeTablePropagations": self.route_table_propagations,
            "subnets": self.subnets
        }

@dataclass
class GatewayEndpoint:
    default_policy: str
    endpoints: List[Dict[str, str]]


class VpcBuilder:
    """Builds VPC configuration with default values and customer inputs"""
    
    @staticmethod
    def str_to_bool(value: str) -> bool:
        return value.lower() == "yes"

    def __init__(self, properties: Dict[str, Any]):
        self.properties = properties
        self.account_name = properties.get('AccountName')
        self.account_type = properties.get('AccountType')
        self.region = properties.get('Region')
        self.ha = properties.get('ApplicationHA', 'SingleAZ')
        self.type = properties.get('ApplicationType', 'External')
        self.third_az = self.str_to_bool(properties.get('ThirdAZ'))
        self.cidrs = properties.get('VPCCIDR') 
        self.costcenter = properties.get('CostCenter')
        self.businessunit = properties.get('BusinessUnit')
        self.environment = properties.get('Environment')
        self.default_security_group_rules_deletion=properties.get('DefaultSecurityGroupRulesDeletion', True),
        self.enable_dns_hostnames=properties.get('EnableDnsHostnames', True),
        self.enable_dns_support=properties.get('EnableDnsSupport', True),
        self.instance_tenancy=properties.get('InstanceTenancy', 'default') 
        
        self.account_contaxt = '-'.join(self.account_name.split('-')[1:-1])
        self.vpc_name = f"vpc-{self.account_contaxt}-{self.environment}-{self.region}"

    def validate_cidr(self, cidr: str) -> bool:
        """Validate CIDR block format"""
        try:
            if not cidr:
                raise ValueError("CIDR cannot be empty")
            ip_network(cidr)
            return True
        except ValueError as e:
            raise ValueError(f"Invalid CIDR block '{cidr}': {str(e)}")
    
    def get_cidrs(self) -> List[str]:
        """Get validated CIDR list"""
        if isinstance(self.cidrs, str):
            # Validate the CIDR
            self.validate_cidr(self.cidrs)
            return [self.cidrs]
        elif isinstance(self.cidrs, list):
            # Validate each CIDR in the list
            for cidr in self.cidrs:
                self.validate_cidr(cidr)
            return self.cidrs
        else:
            raise ValueError("CIDRs must be either a string or a list of strings")


    def _create_route_tables(self) -> List[RouteTable]:
        """Create default route tables with predefined routes"""
        default_routes = [
            Route(
                name="tgw-route",
                destination="0.0.0.0/0",
                type="transitGateway",
                target="tgw-eu-west-2"
            ),
            Route(
                name="s3-gateway",
                type="gatewayEndpoint",
                target="s3"
            )
        ]

        route_tables = [
            RouteTable(name=f"rt-{self.account_contaxt}-{self.environment}-tgw-a", routes=[]),
            RouteTable(name=f"rt-{self.account_contaxt}-{self.environment}-tgw-b", routes=[]),
            RouteTable(name=f"rt-{self.account_contaxt}-{self.environment}-a", routes=default_routes.copy()),
            RouteTable(name=f"rt-{self.account_contaxt}-{self.environment}-b", routes=default_routes.copy())
        ]
        if self.third_az:
            route_tables.extend([
                RouteTable(name=f"rt-{self.account_contaxt}-{self.environment}-tgw-c", routes=[]),
                RouteTable(name=f"rt-{self.account_contaxt}-{self.environment}-c", routes=default_routes.copy()),
            ])
        return route_tables
    
    def _process_tags(self) -> List[Dict[str, str]]:
        """Process tags and add mandatory tags"""
        # Define mandatory tags with their values
        mandatory_tags = {
            "map-migrated": "mig1PLHE0ZI9T"  # Add your mandatory tag here
        }
        
        tags = {
            "costcenter": self.costcenter,
            "businessunit": self.businessunit,
            "environment": self.environment
        }

        # Combine user provided tags with mandatory tags
        # Mandatory tags will override user tags if there's a conflict
        combined_tags = {**tags, **mandatory_tags}
        
        # Convert to list of dictionaries
        return [{"key": k, "value": v} for k, v in combined_tags.items()]

    
    def _calculate_subnet_cidrs(self, vpc_cidr: str, subnets:List[str]) -> Dict[str, str]:
        """Calculate subnet CIDRs based on VPC CIDR and given Subnets List"""
        # Parse the VPC CIDR
        vpc_network = ip_network(vpc_cidr)

        # Define subnet sizes
        subnet_sizes = {
        "lb-public-a": 26,
        "lb-public-b": 26,
        "lb-private-a": 26,
        "lb-private-b": 26,
        "sup-private-a": 25,
        "sup-private-b": 25,
        "web-private-a": 25,
        "web-private-b": 25,
        "app-private-a": 25,
        "app-private-b": 25,
        "data-private-a": 25,
        "data-private-b": 25,
        "data-private-c": 25,
        "tgwattach-a": 28,
        "tgwattach-b": 28,
        "tgwattach-c": 28
    }
        
        subnet_cidrs = {}
        ip_counter = 0
        ips = list(vpc_network.hosts())

        for subnet_name, size in subnet_sizes.items():
            if subnet_name in subnets:
                subnet_cidrs[subnet_name] = str(ip_network(f"{str(IPv4Address(ips[ip_counter]) -1)}/{size}"))
                ip_counter += pow(2, 32-size)
        return subnet_cidrs
    

    def _calculate_subnets(self) -> list[str]:
        """Calculate subnets based on HA and type"""
        subnet_list = []
        if self.ha == "SingleAZ":
            if self.type == "External":
                subnet_list = ["lb-public-a", "lb-public-b", "lb-private-a", "lb-private-b","sup-private-a","web-private-a", "app-private-a","data-private-a","tgwattach-a","tgwattach-b"]
            elif self.type == "Internal":
                subnet_list = ["lb-private-a", "lb-private-b","sup-private-a","web-private-a","app-private-a","data-private-a","tgwattach-a","tgwattach-b"]
        elif self.ha == "MultiAZ":
            if self.type == "External":
                subnet_list = ["lb-public-a","lb-public-b","lb-private-a","lb-private-b","sup-private-a","sup-private-b","web-private-a","web-private-b","app-private-a","app-private-b","data-private-a","data-private-b","tgwattach-a","tgwattach-b"]
            elif self.type == "Internal":
                subnet_list = ["lb-private-a","lb-private-b","sup-private-a","sup-private-b","web-private-a","web-private-b","app-private-a","app-private-b","data-private-a","data-private-b","tgwattach-a","tgwattach-b"]
            if self.third_az:
                subnet_list.append("data-private-c")
                subnet_list.append("tgwattach-c")
        return subnet_list
    
    def _prepare_subnet_list(self) -> list[Subnet]:
        """Prepare subnet list for VPC"""
        subnets = []
        subnet_list = self._calculate_subnets()
        subnet_cidrs = self._calculate_subnet_cidrs(self.cidrs, subnet_list)
        for subnet in subnet_list:
            subnet_name=str(subnet)
            subnets.append(Subnet(
                name=f"{self.account_contaxt}-{self.environment}-{subnet_name}",
                availability_zone=subnet_name.split('-')[-1],
                route_table = f"rt-{self.account_contaxt}-{self.environment}-tgw-{subnet_name.split('-')[-1]}" if subnet_name in ["tgwattach-a", "tgwattach-b", "tgwattach-c"] else f"rt-{self.account_contaxt}-{self.environment}-{subnet_name.split('-')[-1]}",
                ipv4_cidr_block= subnet_cidrs[subnet_name]
            ))
        return subnets
    
    def _prepare_transit_gateway_attachments(self, subnets) -> list[TransitGatewayAttachment]:
        """Prepare transit gateway attachments for VPC"""
        tgw_attachments = []
        if self.account_type == "prod":
            route_table_associations=["tgw-rt-prod"],
            route_table_propagations=[
                "tgw-rt-shared",
                "tgw-rt-prod",
                "tgw-rt-firewall"
            ],
        elif self.account_type == "nonprod":
            route_table_associations=["tgw-rt-nonprod"],
            route_table_propagations=[
                "tgw-rt-shared",
                "tgw-rt-nonprod",
                "tgw-rt-firewall"
            ],
        elif self.account_type == "shared":
            route_table_associations=["tgw-rt-shared"],
            route_table_propagations=[
                "tgw-rt-shared",
                "tgw-rt-prod",
                "tgw-rt-nonprod",
                "tgw-rt-firewall"
            ],
        else:
            raise ValueError(f"Invalid account type: {self.account_type}")
        tgw_attachments.append(TransitGatewayAttachment(
            name=f"{self.account_contaxt}-{self.environment}-tgwattachtest",
            transit_gateway={
                "name": f"tgw-{self.region}",
                "account": "Network"
            },
            route_table_associations= route_table_associations[0],
            route_table_propagations=route_table_propagations[0],
            subnets= [subnet["name"] for subnet in subnets if "tgwattach" in subnet["name"]]
        ))
        return tgw_attachments
    

    def build(self) -> Dict[str, Any]:
        """Build the complete VPC configuration"""
        validated_cidrs = self.get_cidrs()
        subnets = [sn.to_dict() for sn in self._prepare_subnet_list()]
        vpc_config = {
            "name": self.vpc_name,
            "account": self.account_name,
            "region": self.region,
            "defaultSecurityGroupRulesDeletion": True,
            "cidrs": validated_cidrs,
            "internetGateway": True if self.type == "External" else False,
            "routeTables": [rt.to_dict() for rt in self._create_route_tables()],
            "subnets": subnets,
            "transitGatewayAttachments": [tga.to_dict() for tga in self._prepare_transit_gateway_attachments(subnets)],
            "gatewayEndpoints": {
                "defaultPolicy": "Default",
                "endpoints": [{"service": "s3"}]
            },
            "useCentralEndpoints": True,
            "tags": self._process_tags()
        }
        
        return vpc_config

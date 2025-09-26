# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

"""
Library for managing AWS CodeCommit repository operations and account updates.
"""

from account_handler import AccountManager
from vpc_handler import VpcManager
from repository_handler import Repository
import cfnresponse
from typing import Dict, Any
from enum import Enum
import json
import logging
import os
import boto3
from botocore.exceptions import ClientError


logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


# Constants
ALLOWED_REQUEST_TYPES = {'Create'} #'Create'
ACCOUNT_DEFAULT_FILE='accounts-config.yaml'
VPC_DEFAULT_FILE='network-config.yaml'

# Set Git executable path for Lambda environment
os.environ['GIT_PYTHON_GIT_EXECUTABLE'] = '/opt/git/bin/git'


class RepoType(Enum):
    CODECOMMIT = "codecommit"
    GITHUB = "github"

class FeatureType(Enum):
    ADD_ACCOUNT = "add_account"
    ADD_VPC = "add_vpc"

class GitRepoFactory:
    @staticmethod
    def select_repo(repo_type: str, config: Dict):
        if repo_type.lower() == RepoType.CODECOMMIT.value:
            return Repository(
                region=config['region'],
                repository_name=config['repository_name'],
                lza_account_role=config['lza_account_role']
            )
        elif repo_type.lower() == RepoType.GITHUB.value:
            return Repository(
                region=config['region'],
                repository_name=config['repository_name'],
                lza_account_role=config['lza_account_role'],
                repo_type="github",
                github_owner=config['github_owner'],
                github_token=config.get('github_token')
            )
        raise ValueError(f"Unsupported repository type: {repo_type}")


class FeatureProcessor:
    @staticmethod
    def process_feature(feature_type: str, properties: Dict, repo_path: str):
        if feature_type.lower() == FeatureType.ADD_ACCOUNT.value:
            validate_account_event(properties)
            return add_account_in_yaml(properties, repo_path)
        elif feature_type.lower() == FeatureType.ADD_VPC.value:
            validate_vpc_event(properties)
            return add_vpc_in_yaml(properties, repo_path)
        raise ValueError(f"Unsupported feature type: {feature_type}")


class ConfigurationError(Exception):
    """Custom exception for configuration errors"""
    pass

class GitOperationError(Exception):
    """Custom exception for Git operations"""
    pass


def add_account_in_yaml(
    account_properties: Dict[str, str],
    repository_path: str
) -> Dict[str, str]:
    """
    Main entry point for CodeCommit changes.

    Args:
        account_properties: Properties from the event

    Returns:
        Dictionary containing operation results
    """
    manager = AccountManager()

    return manager.process_account_update(
        account_properties=account_properties,
        file_path=f"{repository_path}/{ACCOUNT_DEFAULT_FILE}"
    )

def add_vpc_in_yaml(
    vpc_properties: Dict[str, str],
    repository_path: str
) -> Dict[str, str]:
    """
    Main entry point for CodeCommit changes.

    Args:
        vpc_properties: Properties from the event

    Returns:
        Dictionary containing operation results
    """
    manager = VpcManager()

    return manager.process_vpc_update(
        event=vpc_properties,
        file_path=f"{repository_path}/{VPC_DEFAULT_FILE}"
    )

def validate_event(event: Dict[str, Any]) -> None:
    """
    Validate the incoming CloudFormation event.

    Args:
        event: CloudFormation event dictionary

    Raises:
        ConfigurationError: If event validation fails
    """
    if not isinstance(event, dict):
        raise ConfigurationError("Event must be a dictionary")

    if 'RequestType' not in event:
        raise ConfigurationError("Missing RequestType in event")

    if 'ResourceProperties' not in event:
        raise ConfigurationError("Missing ResourceProperties in event")
    
    if event['ResourceProperties']['FeatureType'] not in ["add_vpc","add_account"]:
        raise ConfigurationError("Unsupported FeatureType in event")


def validate_account_event(properties: Dict[str, Any]) -> None:
    """
    Validate the incoming CloudFormation event.
    
    Args:
        event: CloudFormation event dictionary
    
    Raises:
        ConfigurationError: If event validation fails
    """
        
    required_properties = {'TaskId', 'AccountName', 'Description', 'Email', 'OrganizationalUnit'}
    missing_properties = required_properties - set(properties.keys())
    if missing_properties:
        raise ConfigurationError(f"Missing required properties: {missing_properties}")

def validate_vpc_event(properties: Dict[str, Any]) -> None:
    """
    Validate the incoming CloudFormation event.

    Args:
        event: CloudFormation event dictionary

    Raises:
        ConfigurationError: If event validation fails
    """

    required_properties = {'TaskId', 'AccountName', 'Region', 'ApplicationType', 
        'ApplicationHA', 'VPCCIDR', 'CostCenter', 'Environment', 'BusinessUnit', 'AccountType'}
    missing_properties = required_properties - set(properties.keys())
    if missing_properties:
        raise ConfigurationError(f"Missing required properties: {missing_properties}")

def get_secret_value(secret_name: str, region: str) -> str:
    """
    Retrieve secret value from AWS Secrets Manager.
    
    Args:
        secret_name: Name of the secret in AWS Secrets Manager
        region: AWS region where the secret is stored
        
    Returns:
        Secret value as string
        
    Raises:
        ConfigurationError: If secret retrieval fails
    """
    try:
        secrets_client = boto3.client('secretsmanager', region_name=region)
        response = secrets_client.get_secret_value(SecretId=secret_name)
        secret_string = response['SecretString']
        
        # Parse JSON string and extract Github_PAT value
        secret_data = json.loads(secret_string)
        github_token = secret_data.get(secret_name)
        
        if not github_token:
            raise ConfigurationError(f"'{secret_name}' key not found in secret '{secret_name}'")
            
        return github_token
    except json.JSONDecodeError as e:
        raise ConfigurationError(f"Failed to parse JSON from secret '{secret_name}': {str(e)}")
    except ClientError as e:
        raise ConfigurationError(f"Failed to retrieve secret '{secret_name}': {str(e)}")
    except Exception as e:
        raise ConfigurationError(f"Unexpected error retrieving secret '{secret_name}': {str(e)}")

def get_repository_config() -> Dict[str, str]:
    """
    Get repository configuration from environment variables or defaults.
    
    Returns:
        Dictionary containing repository configuration
    """
    repo_type = os.getenv('REPO_TYPE', 'codecommit').lower()
    region = os.getenv('REGION')
    
    config = {
        'repository_name': os.getenv('REPOSITORY_NAME'),
        'main_branch': os.getenv('MAIN_BRANCH', 'main'),
        'region': region,
        'lza_account_role': os.getenv('LZA_ACCOUNT_ROLE_ARN'),
        'type': repo_type
    }
    
    # Add GitHub specific configuration if needed
    if repo_type == RepoType.GITHUB.value:
        github_token_secret_name = os.getenv('GITHUB_TOKEN_SECRET_NAME')
        if github_token_secret_name:
            github_token = get_secret_value(github_token_secret_name, region)
            config.update({
                'github_owner': os.getenv('GITHUB_OWNER'),
                'github_token': github_token,
            })
        else:
            raise ConfigurationError("GITHUB_TOKEN_SECRET_NAME environment variable is required for GitHub repositories")
        
    return config

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Lambda handler for CloudFormation custom resource.
    
    Args:
        event: CloudFormation event
        context: Lambda context
    
    Returns:
        Response dictionary
    """
    logger.info('Received event: %s', json.dumps(event))
    
    # Add required CloudFormation fields if missing (for testing)
    if 'ResponseURL' not in event:
        event['ResponseURL'] = 'https://test-response-url.com'
    if 'StackId' not in event:
        event['StackId'] = 'test-stack-id'
    if 'RequestId' not in event:
        event['RequestId'] = 'test-request-id'
    if 'LogicalResourceId' not in event:
        event['LogicalResourceId'] = 'test-logical-resource-id'
    
    try:
        # validate event
        validate_event(event)
        
        # Skip if not Create/Update
        if event['RequestType'] not in ALLOWED_REQUEST_TYPES:
            logger.info(f"Skipping {event['RequestType']} event")
            response_data = {'Message': f'Skipped {event["RequestType"]} event'}
            cfnresponse.send(event, context, cfnresponse.SUCCESS, response_data)
            return response_data
        
        # Get repository configuration
        repo_config = get_repository_config()
        
        # Get feature type from event
        feature_type = event['ResourceProperties'].get('FeatureType')
        
        # Initialize repository handler
        repo_type = repo_config.get('type', 'codecommit')
        repo = GitRepoFactory.select_repo(repo_type, repo_config)
        
        # Setup repository
        local_path = f"/tmp/{repo_config['repository_name']}"
        feature_branch=f"feature_{event['ResourceProperties']['TaskId']}"
        
        # Clone and create feature branch
        repo.clone(local_path, repo_config['main_branch'])
        repo.create_branch(local_path, repo_config['main_branch'], feature_branch)
            
    
        # Process changes based on feature type
        FeatureProcessor.process_feature(
            feature_type=feature_type,
            properties=event['ResourceProperties'],
            repo_path=local_path
        )
        
        # Commit and push changes
        commit_message = f"Add new {feature_type.replace('_', ' ')}"
        repo.commit_and_push(
            local_path=local_path,
            commit_message=commit_message,
            branch=feature_branch
        )

        # Create pull request
        pr_link = repo.create_pull_request(
            repository_name=repo_config['repository_name'],
            source_branch=feature_branch,
            target_branch=repo_config['main_branch'],
            title=commit_message,
            description=f"Automated PR for {feature_type}"
        )
        
        # Send success response
        response_data = {'Message': f'Executed {feature_type} with PR: {pr_link}', 'Result': 'Success'}
        cfnresponse.send(event, context, cfnresponse.SUCCESS, response_data)
        return response_data

    except ConfigurationError as ce:
        error_message = f"Configuration error: {str(ce)}"
        logger.error(error_message)
        cfnresponse.send(event, context, cfnresponse.FAILED, {'Error': error_message})
        raise
        
    except GitOperationError as ge:
        error_message = f"Git operation error: {str(ge)}"
        logger.error(error_message)
        cfnresponse.send(event, context, cfnresponse.FAILED, {'Error': error_message})
        raise
        
    except Exception as e:
        error_message = f"Unexpected error: {str(e)}"
        logger.error(error_message)
        cfnresponse.send(event, context, cfnresponse.FAILED, {'Error': error_message})
        raise

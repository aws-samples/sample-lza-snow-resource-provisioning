# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

import logging 
from dataclasses import dataclass
from typing import Dict, Any, Optional
from utils import load_yaml, save_yaml

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

ACCOUNT_DEFAULT_TARGET_KEY = "workloadAccounts"
ACCOUNT_REQUIRED_ACCOUNT_PROPS = {'name', 'email', 'organizationalUnit', 'description'}

class AccountError(Exception):
    """Base exception for account operations"""
    pass

@dataclass
class Account:
    """Account data and operations"""
    name: str
    email: str
    organizational_unit: str
    description: Optional[str] = None

    @classmethod
    def from_properties(cls, props: Dict[str, str]) -> 'Account':
        """Create Account from properties dictionary"""
        return cls(
            name=props.get('AccountName', ''),
            email=props.get('Email', ''),
            organizational_unit=props.get('OrganizationalUnit', ''),
            description=props.get('Description', '')
        )

    def to_dict(self) -> Dict[str, str]:
        """Convert to dictionary format"""
        return {
            'name': self.name,
            'email': self.email,
            'organizationalUnit': self.organizational_unit,
            'description': self.description
        }

class AccountManager:
    """Manages account operations"""
    
    def __init__(self, target_key: str = ACCOUNT_DEFAULT_TARGET_KEY):
        self.target_key = target_key

    def _validate_account(self, account: Account) -> None:
        """Validate account data"""
        missing_fields = ACCOUNT_REQUIRED_ACCOUNT_PROPS - {
            k for k, v in account.to_dict().items() 
            if v and k in ACCOUNT_REQUIRED_ACCOUNT_PROPS
        }
        if missing_fields:
            raise AccountError(f"Missing required fields: {missing_fields}")

    def _validate_uniqueness(self, existing_accounts: list, account: Account) -> None:
        """Validate account uniqueness"""
        for existing in existing_accounts:
            if existing['email'] == account.email:
                raise AccountError(f"Email '{account.email}' already exists")
            if existing['name'] == account.name:
                raise AccountError(f"Account name '{account.name}' already exists")

    def _validate_structure(self, data: Dict[str, Any]) -> None:
        """Validate data structure"""
        if self.target_key not in data:
            raise AccountError(f"'{self.target_key}' not found in data")
        if not isinstance(data[self.target_key], list):
            raise AccountError(f"'{self.target_key}' must be a list")

    def process_account_update(self, account_properties: Dict[str, str], file_path: str) -> Dict[str, str]:
        """Process account update"""
        try:            
            # Create and validate account
            account = Account.from_properties(account_properties)
            self._validate_account(account)

            # Load and validate existing data
            data = load_yaml(file_path)
            self._validate_structure(data)
            self._validate_uniqueness(data[self.target_key], account)

            # Update and save
            data[self.target_key].append(account.to_dict())
            save_yaml(file_path, data)

            logger.info(f"Successfully updated account: {account.name}")
            return {
                'Message': 'Successfully updated accounts YAML',
                'AccountName': account.name,
                'Email': account.email
            }

        except Exception as e:
            logger.warning(f"Account update failed: {e}")
            raise AccountError(f"Account update failed: {e}") from e

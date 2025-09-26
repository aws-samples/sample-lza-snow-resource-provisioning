# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

from lza_integration.account_handler import Account
from lza_integration.account_handler import AccountManager, ACCOUNT_DEFAULT_TARGET_KEY
from lza_integration.account_handler import AccountManager, Account, AccountError
from lza_integration.account_handler import AccountManager, Account, AccountError, ACCOUNT_REQUIRED_ACCOUNT_PROPS
from lza_integration.account_handler import AccountManager, AccountError
from typing import Dict
from unittest.mock import patch, MagicMock
import pytest

class TestAccountHandler:

    def test___init___custom_target_key(self):
        """
        Test that the AccountManager initializes with a custom target key
        when provided as an argument.
        """
        custom_key = "customAccounts"
        manager = AccountManager(custom_key)
        assert manager.target_key == custom_key

    def test___init___default_target_key(self):
        """
        Test that AccountManager initializes with the default target key when no argument is provided.
        """
        manager = AccountManager()
        assert manager.target_key == ACCOUNT_DEFAULT_TARGET_KEY

    def test___init___default_target_key_2(self):
        """
        Test that the AccountManager initializes with the default target key
        when no argument is provided.
        """
        manager = AccountManager()
        assert manager.target_key == ACCOUNT_DEFAULT_TARGET_KEY

    def test__validate_account_2(self):
        """
        Test that _validate_account does not raise an exception when all required fields are present.

        This test verifies that the _validate_account method of AccountManager
        does not raise an AccountError when an Account object is provided with
        all required fields (name, email, organizationalUnit, description) filled.
        """
        account_manager = AccountManager()
        account = Account(
            name="Test Account",
            email="test@example.com",
            organizational_unit="Test OU",
            description="Test Description"
        )

        try:
            account_manager._validate_account(account)
        except AccountError:
            pytest.fail("_validate_account raised AccountError unexpectedly")

    def test__validate_account_missing_fields(self):
        """
        Test that _validate_account raises AccountError when required fields are missing.
        """
        account_manager = AccountManager()
        account = Account(name="", email="", organizational_unit="", description="")

        with pytest.raises(AccountError) as exc_info:
            account_manager._validate_account(account)

        assert str(exc_info.value) == f"Missing required fields: {ACCOUNT_REQUIRED_ACCOUNT_PROPS}"

    def test__validate_structure_1(self):
        """
        Test that _validate_structure raises AccountError when target_key is not in data
        and when the value of target_key is not a list.
        """
        account_manager = AccountManager()

        # Test when target_key is not in data
        with pytest.raises(AccountError, match="'workloadAccounts' not found in data"):
            account_manager._validate_structure({})

        # Test when target_key's value is not a list
        with pytest.raises(AccountError, match="'workloadAccounts' must be a list"):
            account_manager._validate_structure({"workloadAccounts": "not a list"})

    def test__validate_structure_2(self):
        """
        Test that _validate_structure raises an AccountError when the target_key exists in the data
        but its value is not a list.
        """
        account_manager = AccountManager()
        data = {account_manager.target_key: "not a list"}

        with pytest.raises(AccountError) as exc_info:
            account_manager._validate_structure(data)

        assert str(exc_info.value) == f"'{account_manager.target_key}' must be a list"

    def test__validate_structure_3(self):
        """
        Test that _validate_structure raises an AccountError when the target_key is not in the data.

        This test ensures that the method correctly identifies and raises an exception
        when the expected key is missing from the input dictionary.
        """
        manager = AccountManager(target_key="testKey")
        data = {"wrongKey": []}

        with pytest.raises(AccountError) as exc_info:
            manager._validate_structure(data)

        assert str(exc_info.value) == "'testKey' not found in data"

    def test__validate_structure_missing_target_key(self):
        """
        Test _validate_structure when the target key is missing from the input data.
        This should raise an AccountError with a specific error message.
        """
        account_manager = AccountManager()
        data = {}
        with pytest.raises(AccountError) as exc_info:
            account_manager._validate_structure(data)
        assert str(exc_info.value) == f"'{account_manager.target_key}' not found in data"

    def test__validate_structure_non_list_target_key(self):
        """
        Test _validate_structure when the target key exists but is not a list.
        This should raise an AccountError with a specific error message.
        """
        account_manager = AccountManager()
        data = {account_manager.target_key: "not a list"}
        with pytest.raises(AccountError) as exc_info:
            account_manager._validate_structure(data)
        assert str(exc_info.value) == f"'{account_manager.target_key}' must be a list"

    def test__validate_uniqueness_2(self):
        """
        Test that _validate_uniqueness raises AccountError when account name already exists
        but email is unique.
        """
        account_manager = AccountManager()
        existing_accounts = [
            {'email': 'existing@example.com', 'name': 'Existing Account'}
        ]
        new_account = Account(
            name='Existing Account',
            email='new@example.com',
            organizational_unit='TestOU',
            description='Test account'
        )

        with pytest.raises(AccountError, match="Account name 'Existing Account' already exists"):
            account_manager._validate_uniqueness(existing_accounts, new_account)

    def test__validate_uniqueness_3(self):
        """
        Test that _validate_uniqueness raises an AccountError when an account with the same email already exists,
        but the account names are different.
        """
        manager = AccountManager()
        existing_accounts = [
            {'email': 'test@example.com', 'name': 'Existing Account'}
        ]
        new_account = Account(name='New Account', email='test@example.com', organizational_unit='OU')

        with pytest.raises(AccountError) as exc_info:
            manager._validate_uniqueness(existing_accounts, new_account)

        assert str(exc_info.value) == "Email 'test@example.com' already exists"

    def test__validate_uniqueness_raises_error_for_duplicate_email_and_name(self):
        """
        Test that _validate_uniqueness raises an AccountError when both email and name already exist.
        """
        manager = AccountManager()
        existing_accounts = [
            {'email': 'test@example.com', 'name': 'Test Account'},
            {'email': 'another@example.com', 'name': 'Another Account'}
        ]
        account = Account(name='Test Account', email='test@example.com', organizational_unit='OU')

        with pytest.raises(AccountError, match="Email 'test@example.com' already exists"):
            manager._validate_uniqueness(existing_accounts, account)

    def test_from_properties_with_all_fields(self):
        """
        Test the from_properties method of Account class when all fields are provided.
        Ensures that an Account object is correctly created with the given properties.
        """
        props: Dict[str, str] = {
            'AccountName': 'TestAccount',
            'Email': 'test@example.com',
            'OrganizationalUnit': 'TestOU',
            'Description': 'Test account description'
        }
        account = Account.from_properties(props)

        assert account.name == 'TestAccount'
        assert account.email == 'test@example.com'
        assert account.organizational_unit == 'TestOU'
        assert account.description == 'Test account description'

    def test_from_properties_with_empty_dict(self):
        """
        Test the from_properties method with an empty dictionary.
        This tests the edge case where all properties are missing,
        resulting in an Account object with empty string values.
        """
        empty_props = {}
        account = Account.from_properties(empty_props)
        assert account.name == ''
        assert account.email == ''
        assert account.organizational_unit == ''
        assert account.description == ''

    def test_from_properties_with_extra_properties(self):
        """
        Test the from_properties method with a dictionary containing extra properties.
        This tests the edge case where additional unexpected properties are provided,
        ensuring they are ignored and don't affect the Account object creation.
        """
        extra_props = {
            'AccountName': 'TestAccount',
            'Email': 'test@example.com',
            'OrganizationalUnit': 'TestOU',
            'Description': 'Test Description',
            'ExtraProperty': 'Should be ignored'
        }
        account = Account.from_properties(extra_props)
        assert account.name == 'TestAccount'
        assert account.email == 'test@example.com'
        assert account.organizational_unit == 'TestOU'
        assert account.description == 'Test Description'
        assert not hasattr(account, 'ExtraProperty')

    def test_from_properties_with_missing_properties(self):
        """
        Test the from_properties method with a dictionary missing some properties.
        This tests the edge case where some properties are missing,
        resulting in an Account object with empty string values for those properties.
        """
        incomplete_props = {'AccountName': 'TestAccount', 'Email': 'test@example.com'}
        account = Account.from_properties(incomplete_props)
        assert account.name == 'TestAccount'
        assert account.email == 'test@example.com'
        assert account.organizational_unit == ''
        assert account.description == ''

    def test_process_account_update_1(self):
        """
        Test successful account update with valid input.

        This test verifies that the process_account_update method correctly
        processes a valid account update, updates the YAML file, and returns
        the expected success message with account details.
        """
        account_manager = AccountManager()
        account_properties = {
            'AccountName': 'TestAccount',
            'Email': 'test@example.com',
            'OrganizationalUnit': 'TestOU',
            'Description': 'Test account'
        }
        file_path = 'test_accounts.yaml'

        mock_data = {'workloadAccounts': []}

        with patch('lza_integration.account_handler.load_yaml', return_value=mock_data), \
             patch('lza_integration.account_handler.save_yaml') as mock_save_yaml:

            result = account_manager.process_account_update(account_properties, file_path)

            assert result == {
                'Message': 'Successfully updated accounts YAML',
                'AccountName': 'TestAccount',
                'Email': 'test@example.com'
            }

            mock_save_yaml.assert_called_once_with(file_path, {
                'workloadAccounts': [{
                    'name': 'TestAccount',
                    'email': 'test@example.com',
                    'organizationalUnit': 'TestOU',
                    'description': 'Test account'
                }]
            })

    def test_process_account_update_duplicate_account_name(self):
        """
        Test that process_account_update raises AccountError when trying to add an account with an existing name.
        """
        account_manager = AccountManager()
        account_properties = {
            'AccountName': 'ExistingAccount',
            'Email': 'new@example.com',
            'OrganizationalUnit': 'TestOU',
            'Description': 'Test description'
        }
        file_path = 'test_file.yaml'

        mock_data = {
            'workloadAccounts': [
                {'name': 'ExistingAccount', 'email': 'existing@example.com', 'organizationalUnit': 'ExistingOU'}
            ]
        }

        with patch('lza_integration.account_handler.load_yaml', return_value=mock_data):
            with pytest.raises(AccountError, match="Account name 'ExistingAccount' already exists"):
                account_manager.process_account_update(account_properties, file_path)

    def test_process_account_update_duplicate_email(self):
        """
        Test that process_account_update raises AccountError when trying to add an account with an existing email.
        """
        account_manager = AccountManager()
        account_properties = {
            'AccountName': 'TestAccount',
            'Email': 'existing@example.com',
            'OrganizationalUnit': 'TestOU',
            'Description': 'Test description'
        }
        file_path = 'test_file.yaml'

        mock_data = {
            'workloadAccounts': [
                {'name': 'ExistingAccount', 'email': 'existing@example.com', 'organizationalUnit': 'ExistingOU'}
            ]
        }

        with patch('lza_integration.account_handler.load_yaml', return_value=mock_data):
            with pytest.raises(AccountError, match="Email 'existing@example.com' already exists"):
                account_manager.process_account_update(account_properties, file_path)

    def test_process_account_update_invalid_yaml_structure(self):
        """
        Test that process_account_update raises AccountError when the YAML file has an invalid structure.
        """
        account_manager = AccountManager()
        account_properties = {
            'AccountName': 'TestAccount',
            'Email': 'test@example.com',
            'OrganizationalUnit': 'TestOU',
            'Description': 'Test description'
        }
        file_path = 'test_file.yaml'

        mock_data = {
            'workloadAccounts': 'Not a list'  # Invalid structure
        }

        with patch('lza_integration.account_handler.load_yaml', return_value=mock_data):
            with pytest.raises(AccountError, match="'workloadAccounts' must be a list"):
                account_manager.process_account_update(account_properties, file_path)

    def test_process_account_update_missing_required_fields(self):
        """
        Test that process_account_update raises AccountError when required fields are missing.
        """
        account_manager = AccountManager()
        account_properties = {
            'AccountName': 'TestAccount',
            'Email': 'test@example.com',
            # Missing 'OrganizationalUnit'
            'Description': 'Test description'
        }
        file_path = 'test_file.yaml'

        with pytest.raises(AccountError, match="Missing required fields"):
            account_manager.process_account_update(account_properties, file_path)

    def test_process_account_update_missing_target_key(self):
        """
        Test that process_account_update raises AccountError when the target key is missing in the YAML file.
        """
        account_manager = AccountManager()
        account_properties = {
            'AccountName': 'TestAccount',
            'Email': 'test@example.com',
            'OrganizationalUnit': 'TestOU',
            'Description': 'Test description'
        }
        file_path = 'test_file.yaml'

        mock_data = {
            'someOtherKey': []  # Missing 'workloadAccounts' key
        }

        with patch('lza_integration.account_handler.load_yaml', return_value=mock_data):
            with pytest.raises(AccountError, match="'workloadAccounts' not found in data"):
                account_manager.process_account_update(account_properties, file_path)

    def test_to_dict_1(self):
        """
        Test that the to_dict method correctly converts an Account object to a dictionary.

        This test creates an Account object with sample data and verifies that the to_dict
        method returns a dictionary with the correct key-value pairs.
        """
        # Create an Account object with sample data
        account = Account(
            name="Test Account",
            email="test@example.com",
            organizational_unit="TestOU",
            description="Test Description"
        )

        # Call the to_dict method
        result = account.to_dict()

        # Assert that the result is a dictionary with the expected key-value pairs
        assert result == {
            'name': "Test Account",
            'email': "test@example.com",
            'organizationalUnit': "TestOU",
            'description': "Test Description"
        }

    def test_to_dict_returns_expected_dictionary(self):
        """
        Test that the to_dict method returns a dictionary with the expected keys and values.
        """
        account = Account(
            name="Test Account",
            email="test@example.com",
            organizational_unit="Test OU",
            description="Test Description"
        )
        expected_dict = {
            'name': "Test Account",
            'email': "test@example.com",
            'organizationalUnit': "Test OU",
            'description': "Test Description"
        }
        assert account.to_dict() == expected_dict

    def test_validate_account_missing_required_fields(self):
        """
        Test that _validate_account raises an AccountError when required fields are missing.
        """
        account_manager = AccountManager()
        account = Account(name="", email="", organizational_unit="", description="")

        with pytest.raises(AccountError) as exc_info:
            account_manager._validate_account(account)

        assert "Missing required fields:" in str(exc_info.value)
        assert "name" in str(exc_info.value)
        assert "email" in str(exc_info.value)
        assert "organizationalUnit" in str(exc_info.value)

    def test_validate_uniqueness_existing_email(self):
        """
        Test _validate_uniqueness method with an existing email.
        This test verifies that an AccountError is raised when an account
        with an existing email is validated.
        """
        account_manager = AccountManager()
        existing_accounts = [
            {'email': 'existing@example.com', 'name': 'Existing Account'}
        ]
        account = Account(name='New Account', email='existing@example.com', 
                          organizational_unit='OU', description='Description')

        with pytest.raises(AccountError) as exc_info:
            account_manager._validate_uniqueness(existing_accounts, account)

        assert str(exc_info.value) == "Email 'existing@example.com' already exists"

    def test_validate_uniqueness_existing_name(self):
        """
        Test _validate_uniqueness method with an existing account name.
        This test verifies that an AccountError is raised when an account
        with an existing name is validated.
        """
        account_manager = AccountManager()
        existing_accounts = [
            {'email': 'existing@example.com', 'name': 'Existing Account'}
        ]
        account = Account(name='Existing Account', email='new@example.com', 
                          organizational_unit='OU', description='Description')

        with pytest.raises(AccountError) as exc_info:
            account_manager._validate_uniqueness(existing_accounts, account)

        assert str(exc_info.value) == "Account name 'Existing Account' already exists"

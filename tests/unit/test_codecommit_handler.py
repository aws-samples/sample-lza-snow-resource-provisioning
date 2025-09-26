# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

from botocore.exceptions import ClientError
from lza_integration.codecommit_handler import CodeCommit
from lza_integration.codecommit_handler import CodeCommit, CodeCommitClassError
from lza_integration.codecommit_handler import CodeCommit, CodeCommitCloneError
from lza_integration.codecommit_handler import CodeCommit, CodeCommitCloneError, CodeCommitClassError
from pathlib import Path
from unittest.mock import MagicMock
from unittest.mock import Mock, patch
from unittest.mock import patch, MagicMock
import pytest
import subprocess
import unittest

class TestCodecommitHandler(unittest.TestCase):

    def test___init___1(self):
        """
        Test the initialization of CodeCommit class with required parameters.

        This test verifies that the CodeCommit class is correctly initialized
        with a region and repository name, and that the boto3 client is created
        with the specified region.
        """
        region = "us-west-2"
        repository_name = "test-repo"

        codecommit = CodeCommit(region, repository_name)

        assert codecommit.region == region
        assert codecommit.repository_name == repository_name
        assert codecommit.profile is None
        assert codecommit.codecommit.meta.region_name == region

    def test__get_clone_url_2(self):
        """
        Test the _get_clone_url method when no profile is provided.

        This test verifies that the method returns the correct clone URL format
        when the CodeCommit instance is initialized without a profile.
        The expected URL should not include a profile name.
        """
        # Arrange
        region = "us-west-2"
        repository_name = "test-repo"
        codecommit = CodeCommit(region=region, repository_name=repository_name)

        # Act
        result = codecommit._get_clone_url()

        # Assert
        expected_url = f"codecommit::{region}://{repository_name}"
        assert result == expected_url, f"Expected {expected_url}, but got {result}"

    def test__get_clone_url_with_profile(self):
        """
        Test _get_clone_url method when profile is provided.
        This tests the edge case where the profile attribute is set.
        """
        codecommit = CodeCommit(region="us-west-2", repository_name="test-repo", profile="test-profile")
        expected_url = "codecommit::us-west-2://test-profile@test-repo"
        assert codecommit._get_clone_url() == expected_url

    def test__get_clone_url_with_profile_2(self):
        """
        Test _get_clone_url method when profile is provided.

        This test verifies that the _get_clone_url method returns the correct URL
        format when a profile is specified in the CodeCommit instance.

        Expected behavior:
        - The method should return a URL that includes the profile in the format:
          f"codecommit::{self.region}://{self.profile}@{self.repository_name}"
        """
        # Arrange
        region = "us-west-2"
        repository_name = "test-repo"
        profile = "test-profile"
        codecommit = CodeCommit(region, repository_name, profile)

        # Act
        result = codecommit._get_clone_url()

        # Assert
        expected_url = f"codecommit::{region}://{profile}@{repository_name}"
        assert result == expected_url

    def test__get_clone_url_without_profile(self):
        """
        Test _get_clone_url method when profile is not provided.
        This tests the edge case where the profile attribute is None or an empty string.
        """
        codecommit = CodeCommit(region="us-west-2", repository_name="test-repo")
        expected_url = "codecommit::us-west-2://test-repo"
        assert codecommit._get_clone_url() == expected_url

    def test__prepare_directory_3(self):
        """
        Test that _prepare_directory creates a new directory when the path does not exist.

        This test verifies that when the local_path does not exist, the _prepare_directory
        method creates the directory using mkdir with parents=True.
        """
        codecommit = CodeCommit('us-west-2', 'test-repo')
        non_existent_path = Path('/tmp/non_existent_directory')

        # Ensure the path doesn't exist before the test
        if non_existent_path.exists():
            non_existent_path.rmdir()

        codecommit._prepare_directory(non_existent_path)

        assert non_existent_path.exists()
        assert non_existent_path.is_dir()

        # Clean up
        non_existent_path.rmdir()

    def test_clone_subprocess_error(self):
        """
        Test handling of subprocess.CalledProcessError during git clone operation.
        This tests the edge case where the git clone command fails.
        """
        with patch('pathlib.Path.exists', return_value=False), \
             patch('pathlib.Path.mkdir'), \
             patch('subprocess.run', side_effect=subprocess.CalledProcessError(1, 'git clone', stderr='Git clone failed')):

            codecommit = CodeCommit('us-west-2', 'test-repo')
            with self.assertRaises(CodeCommitCloneError) as context:
                codecommit.clone('/path/to/dir')

            self.assertIn('Git cloneclone failed: Git clone failed', str(context.exception))

    def test_clone_successful(self):
        """
        Test the clone method of CodeCommit class for successful execution.

        This test verifies that:
        1. The _prepare_directory method is called with the correct path.
        2. The _get_clone_url method is called to obtain the clone URL.
        3. The subprocess.run is called with the correct git clone command.
        4. No exceptions are raised during the cloning process.
        """
        with patch('lza_integration.codecommit_handler.subprocess.run') as mock_run, \
             patch.object(CodeCommit, '_prepare_directory') as mock_prepare, \
             patch.object(CodeCommit, '_get_clone_url') as mock_get_url:

            mock_get_url.return_value = 'codecommit::us-west-2://test-repo'
            mock_run.return_value = MagicMock(returncode=0)

            codecommit = CodeCommit('us-west-2', 'test-repo')
            codecommit.clone('/path/to/local/repo')

            mock_prepare.assert_called_once_with(Path('/path/to/local/repo'))
            mock_get_url.assert_called_once()
            mock_run.assert_called_once_with(
                ['git', 'clone', '--branch', 'main', '--single-branch', 'codecommit::us-west-2://test-repo', '/path/to/local/repo'],
                capture_output=True,
                text=True,
                check=True
            )

    def test_commit_and_push_exception_handling(self):
        """
        Test that the commit_and_push method properly handles and raises a CodeCommitClassError
        when an exception occurs during the commit and push process.
        """
        # Mock the repo object
        mock_repo = MagicMock()
        mock_repo.git.add.side_effect = Exception("Git add failed")

        # Create CodeCommit instance
        codecommit = CodeCommit("us-west-2", "test-repo")

        # Test exception handling
        with pytest.raises(CodeCommitClassError) as exc_info:
            codecommit.commit_and_push(mock_repo, "Test commit", "main")

        assert str(exc_info.value) == "Error during commit and push: Git add failed"

    def test_commit_and_push_successful(self):
        """
        Test successful commit and push operation.

        This test verifies that the commit_and_push method successfully
        adds all changes, commits with the given message, and pushes to
        the specified branch when no errors occur.
        """
        # Mock the necessary objects and methods
        mock_repo = Mock()
        mock_index = Mock()
        mock_origin = Mock()
        mock_repo.index = mock_index
        mock_repo.remote.return_value = mock_origin

        # Create a CodeCommit instance
        codecommit = CodeCommit(region='us-west-2', repository_name='test-repo')

        # Call the method under test
        codecommit.commit_and_push(mock_repo, "Test commit", "main")

        # Assert that the expected methods were called
        mock_repo.git.add.assert_called_once_with(A=True)
        mock_index.commit.assert_called_once_with("Test commit")
        mock_repo.remote.assert_called_once_with(name='origin')
        mock_origin.push.assert_called_once_with(refspec='refs/heads/main')


    def test_create_pull_request_1(self):
        """
        Test that create_pull_request method successfully creates a pull request and returns the pull request ID.
        """
        mock_codecommit = MagicMock()
        mock_codecommit.create_pull_request.return_value = {
            'pullRequest': {'pullRequestId': 'test-pr-id'}
        }

        codecommit = CodeCommit('us-west-2', 'test-repo')
        codecommit.codecommit = mock_codecommit

        result = codecommit.create_pull_request(
            'test-repo',
            'source-branch',
            'target-branch',
            'Test PR',
            'This is a test pull request'
        )

        mock_codecommit.create_pull_request.assert_called_once_with(
            title='Test PR',
            targets=[
                {
                    'repositoryName': 'test-repo',
                    'sourceReference': 'source-branch',
                    'destinationReference': 'target-branch'
                }
            ],
            description='This is a test pull request'
        )

        self.assertEqual(result, 'test-pr-id')

    def test_create_pull_request_exception_handling(self):
        """
        Test that the create_pull_request method properly handles and raises a CodeCommitClassError
        when an exception occurs during the API call.
        """
        # Mock the CodeCommit client
        mock_client = Mock()
        mock_client.create_pull_request.side_effect = ClientError(
            {'Error': {'Code': 'SomeAWSError', 'Message': 'An AWS error occurred'}},
            'create_pull_request'
        )

        # Create CodeCommit instance with mocked client
        codecommit = CodeCommit('us-west-2', 'test-repo')
        codecommit.codecommit = mock_client

        # Test the method
        with pytest.raises(CodeCommitClassError) as exc_info:
            codecommit.create_pull_request('test-repo', 'source-branch', 'target-branch', 'Test PR', 'Test Description')

        assert str(exc_info.value).startswith("Error creating pull request:")


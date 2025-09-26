# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

import os
import git
import boto3
import logging
import requests
import subprocess
from pathlib import Path
from typing import Optional, Literal
from typing import Optional, Literal

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class RepositoryCloneError(Exception):
    """Custom exception for Repository clone errors"""
    pass

class RepositoryClassError(Exception):
    """Custom exception for Repository class errors"""
    pass


class Repository:
    def __init__(self, region, repository_name: str, lza_account_role: str, profile: Optional[str] = None,
                 repo_type: Literal["codecommit", "github"] = "codecommit", github_owner: Optional[str] = None,
                 github_token: Optional[str] = None):
        """
        Initialize repository handler for CodeCommit or GitHub.
        
        Args:
            repository_name: Name of the CodeCommit/Github repository
            region: AWS region
            lza_account_role: AWS role ARN to assume
            profile: AWS profile name (optional)
            repo_type: Repository type, either "codecommit" or "github"
            github_owner: GitHub repository owner/organization (required for GitHub repos)
            github_token: Name of the secret in AWS Secrets Manager containing GitHub token (required for GitHub repos)
        """
        self.repository_name = repository_name
        self.profile = profile
        self.region = region
        self.repo_type = repo_type
        self.github_owner = github_owner
        
        # Create a copy of the current environment
        self.env = os.environ.copy()
        
        # Setup for CodeCommit
        if self.repo_type == "codecommit":
            sts_connection = boto3.client('sts')
            lza_account_temp_creds = sts_connection.assume_role(
                RoleArn=lza_account_role,
                RoleSessionName="LZA_SNOW_INTEGRATION"
            )

            self.access_key = lza_account_temp_creds['Credentials']['AccessKeyId']
            self.secret_key = lza_account_temp_creds['Credentials']['SecretAccessKey']
            self.session_token = lza_account_temp_creds['Credentials']['SessionToken']
            
            # Add AWS credentials to environment
            self.env['AWS_ACCESS_KEY_ID'] = self.access_key
            self.env['AWS_SECRET_ACCESS_KEY'] = self.secret_key
            self.env['AWS_SESSION_TOKEN'] = self.session_token
            self.env['AWS_DEFAULT_REGION'] = self.region
                
            self.codecommit = boto3.client('codecommit', 
                aws_access_key_id=self.access_key,
                aws_secret_access_key=self.secret_key,
                aws_session_token=self.session_token,
                region_name=self.region)
        
        # Setup for GitHub
        elif self.repo_type == "github":
            if not github_owner or not github_token:
                raise RepositoryClassError("GitHub owner and token are required for GitHub repositories")
            
            # Use the provided GitHub token directly
            self.github_token = github_token
            self.env['GITHUB_TOKEN'] = self.github_token
        else:
            raise RepositoryClassError(f"Unsupported repository type: {repo_type}")
        
    def _get_clone_url(self) -> str:
        """
        Get the repository clone URL.
        
        Returns:
            str: Clone URL
        """
        if self.repo_type == "codecommit":
            if self.profile:
                return f"codecommit::{self.region}://{self.profile}@{self.repository_name}"
            return f"codecommit::{self.region}://{self.repository_name}"
        elif self.repo_type == "github":
            return f"https://{self.github_token}@github.com/{self.github_owner}/{self.repository_name}.git"
        else:
            raise RepositoryClassError(f"Unsupported repository type: {self.repo_type}")

    def _prepare_directory(self, local_path: Path) -> None:
        """
        Prepare local directory for cloning.
        
        Args:
            local_path: Path to local directory
            
        Raises:
            RepositoryCloneError: If directory preparation fails
        """
        try:
            if local_path.exists():
                if local_path.is_dir() and any(local_path.iterdir()):
                    raise RepositoryCloneError(f"Directory {local_path} is not empty")
            else:
                local_path.mkdir(parents=True)
        except Exception as e:
            logger.warning("Directory preparation failed, re-raising as RepositoryClassError")
            raise RepositoryClassError(f"Failed to prepare directory: {local_path}") from e

    def clone(self, local_path: str, branch: str = 'main') -> None:
        """
        Clone the repository.
        
        Args:
            local_path: Local path to clone repository to
            branch: Branch to clone (default: main)
            
        Raises:
            RepositoryCloneError: If clone operation fails
        """
        try:
            # Convert to Path object and resolve to absolute path
            path = Path(local_path).resolve()
            
            # Prepare directory
            self._prepare_directory(path)
            
            # Get clone URL
            clone_url = self._get_clone_url()
            
            logger.info(f"Cloning repository {self.repository_name} to {local_path}")
            
            # Use a list of arguments to prevent shell injection
            cmd = [
                'git',
                'clone',
                '--branch', branch,
                '--single-branch',
                clone_url,
                str(path)
            ]
            
            # Execute clone command
            subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True,
                shell=False,  # Explicitly disable shell
                cwd=None,     # Don't specify working directory
                env=self.env      # Pass the modified environment
            )
            
            logger.info(f"Successfully cloned repository to {local_path}")
            
        except subprocess.CalledProcessError as e:
            logger.warning("Git clone subprocess failed, re-raising as RepositoryCloneError")
            raise RepositoryCloneError(f"Git clone failed: {e.stderr}") from e
        except Exception as e:
            logger.warning("Clone operation failed, re-raising as RepositoryClassError")
            raise RepositoryClassError(f"Clone operation failed: {str(e)}") from e
    
    def create_branch(self, local_path, main_branch, branch_name):
        """Create a new branch in the repository from main"""
        repo = git.Repo(Path(local_path))
        repo.git.checkout(main_branch)
        logger.info("Checked out main branch")
        try:
            repo.git.checkout('-b', branch_name)
            logger.info(f"Successfully created and checked out branch: {branch_name}")
        except Exception as e:
            logger.warning("Branch creation failed, re-raising as RepositoryClassError")
            raise RepositoryClassError(f"Error creating branch: {str(e)}") from e
    
    def commit_and_push(self, local_path, commit_message, branch):
        """Commit and push changes to repository"""
        try:
            repo = git.Repo(Path(local_path))
            with repo.git.custom_environment(**self.env):
                repo.git.add(A=True)
                repo.index.commit(commit_message)
                origin = repo.remote(name='origin')
                origin.push(refspec=f'refs/heads/{branch}')
            logger.info("Successfully committed and pushed changes")
        except Exception as e:
            raise RepositoryClassError(f"Error during commit and push: {str(e)}")
        
    def create_pull_request(self, repository_name, source_branch, target_branch, title, description):
        """Create a pull request in CodeCommit or GitHub"""
        try:
            if self.repo_type == "codecommit":
                pr = self.codecommit.create_pull_request(
                    title=title,
                    targets=[
                        {
                            'repositoryName': repository_name,
                            'sourceReference': source_branch,
                            'destinationReference': target_branch
                        }
                    ],
                    description=description
                )
                logger.info("Successfully created pull request in CodeCommit")
                return pr['pullRequest']['pullRequestId']
            
            elif self.repo_type == "github":
                url = f"https://api.github.com/repos/{self.github_owner}/{repository_name}/pulls"
                headers = {
                    "Authorization": f"token {self.github_token}",
                    "Accept": "application/vnd.github.v3+json"
                }
                data = {
                    "title": title,
                    "body": description,
                    "head": source_branch,
                    "base": target_branch
                }
                
                response = requests.post(url, headers=headers, json=data, timeout=30)
                response.raise_for_status()
                pr_data = response.json()
                logger.info("Successfully created pull request in GitHub")
                return pr_data["number"]
            
            else:
                raise RepositoryClassError(f"Unsupported repository type: {self.repo_type}")
                
        except requests.exceptions.RequestException as e:
            raise RepositoryClassError(f"Error creating GitHub pull request: {str(e)}")
        except Exception as e:
            raise RepositoryClassError(f"Error creating pull request: {str(e)}")
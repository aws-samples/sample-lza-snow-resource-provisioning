# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

import logging
from ruamel.yaml import YAML
from typing import Dict, Any
from pathlib import Path

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

def get_yaml_handler() -> YAML:
    """
    Create and configure YAML handler with specific formatting settings.
    
    Returns:
        YAML: Configured YAML handler instance
    """
    yaml = YAML()
    yaml.preserve_quotes = True
    yaml.indent(mapping=2, sequence=4, offset=2)
    yaml.width = 4096  # Prevent line wrapping
    return yaml

def load_yaml(file_path: str) -> Dict[str, Any]:
    """
    Load and parse YAML file while preserving comments.
    
    Args:
        file_path: Path to the YAML file to load
        
    Returns:
        Dict containing parsed YAML content
        
    Raises:
        FileNotFoundError: If specified file doesn't exist
        Exception: For other YAML processing errors
    """
    path = Path(file_path)
    logger.info(f"Attempting to load YAML file: {path.absolute()}")
    
    try:
        if not path.exists():
            logger.error(f"File not found: {path.absolute()}")
            raise FileNotFoundError(f"YAML file not found: {path.absolute()}")
            
        with path.open('r') as file:
            yaml = get_yaml_handler()
            data = yaml.load(file) or {}
            logger.info(f"Successfully loaded YAML file: {path.name}")
            return data
            
    except FileNotFoundError:
        raise
    except Exception as e:
        error_msg = f"Error loading YAML file {path.name}: {str(e)}"
        logger.warning(error_msg)
        raise

def save_yaml(file_path: str, data: Dict[str, Any]) -> None:
    """
    Save data to YAML file while preserving comments.
    
    Args:
        file_path: Path where to save the YAML file
        data: Dictionary containing data to save
        
    Raises:
        Exception: If saving operation fails
    """
    path = Path(file_path)
    logger.info(f"Attempting to save YAML file: {path.absolute()}")
    
    try:
        # Create directory if it doesn't exist
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with path.open('w') as file:
            yaml = get_yaml_handler()
            yaml.dump(data, file)
            
        logger.info(f"Successfully saved YAML file: {path.name}")
        
    except Exception as e:
        error_msg = f"Error saving YAML file {path.name}: {str(e)}"
        logger.warning(error_msg)
        raise

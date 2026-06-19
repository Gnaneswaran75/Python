"""
D365 Finance and Operations OData Entity Update Script
This script demonstrates how to update data in a D365 FO Data Entity
using OData API calls with authentication.

Data Entity: InterfaceBiztalkBroadcastlogEntity
"""

import requests
import json
from typing import Dict, List, Any, Optional
import logging
from requests.auth import HTTPBasicAuth
from urllib.parse import quote

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class D365ODataClient:
    """
    Client for interacting with D365 Finance and Operations OData API
    """

    def __init__(
        self,
        environment_url: str,
        client_id: str,
        client_secret: str,
        tenant_id: str,
        username: Optional[str] = None,
        password: Optional[str] = None
    ):
        """
        Initialize D365 OData Client

        Args:
            environment_url: D365 environment URL (e.g., https://your-env.dynamics.com)
            client_id: Azure AD Application Client ID
            client_secret: Azure AD Application Client Secret
            tenant_id: Azure AD Tenant ID
            username: Optional username for basic auth (alternative to OAuth)
            password: Optional password for basic auth (alternative to OAuth)
        """
        self.environment_url = environment_url.rstrip('/')
        self.client_id = client_id
        self.client_secret = client_secret
        self.tenant_id = tenant_id
        self.username = username
        self.password = password
        self.access_token = None
        self.token_expiry = None
        self.session = requests.Session()

    def get_oauth_token(self) -> str:
        """
        Obtain OAuth2 token from Azure AD

        Returns:
            Access token string
        """
        token_url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"

        payload = {
            'grant_type': 'client_credentials',
            'client_id': self.client_id,
            'client_secret': self.client_secret,
            'scope': f'{self.environment_url}/.default'
        }

        try:
            response = requests.post(token_url, data=payload)
            response.raise_for_status()
            token_data = response.json()
            self.access_token = token_data['access_token']
            logger.info("Successfully obtained OAuth2 token")
            return self.access_token
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to obtain OAuth2 token: {str(e)}")
            raise

    def get_headers(self) -> Dict[str, str]:
        """
        Get headers for API requests with authentication

        Returns:
            Dictionary of headers
        """
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }

        if self.username and self.password:
            # Using basic authentication
            self.session.auth = HTTPBasicAuth(self.username, self.password)
        else:
            # Using OAuth2
            if not self.access_token:
                self.get_oauth_token()
            headers['Authorization'] = f'Bearer {self.access_token}'

        return headers

    def get_entity(
        self,
        entity_name: str,
        key: str,
        expand: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get a single entity record by key

        Args:
            entity_name: Name of the data entity
            key: Entity key value
            expand: Optional OData $expand parameter for related entities

        Returns:
            Entity data as dictionary
        """
        url = f"{self.environment_url}/data/{entity_name}('{quote(key)}')"

        if expand:
            url += f"?$expand={expand}"

        try:
            response = self.session.get(url, headers=self.get_headers())
            response.raise_for_status()
            logger.info(f"Successfully retrieved entity: {entity_name}")
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to get entity {entity_name}: {str(e)}")
            raise

    def get_entities(
        self,
        entity_name: str,
        filter_query: Optional[str] = None,
        select: Optional[List[str]] = None,
        expand: Optional[str] = None,
        top: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Get multiple entity records with optional filtering and selection

        Args:
            entity_name: Name of the data entity
            filter_query: OData $filter query (e.g., "startswith(name, 'A')")
            select: List of fields to select
            expand: Optional OData $expand parameter for related entities
            top: Maximum number of records to retrieve

        Returns:
            List of entity records
        """
        url = f"{self.environment_url}/data/{entity_name}"
        params = []

        if filter_query:
            params.append(f"$filter={filter_query}")

        if select:
            select_str = ','.join(select)
            params.append(f"$select={select_str}")

        if expand:
            params.append(f"$expand={expand}")

        params.append(f"$top={top}")

        if params:
            url += "?" + "&".join(params)

        try:
            response = self.session.get(url, headers=self.get_headers())
            response.raise_for_status()
            result = response.json()
            entities = result.get('value', [])
            logger.info(f"Successfully retrieved {len(entities)} entities from {entity_name}")
            return entities
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to get entities from {entity_name}: {str(e)}")
            raise

    def update_entity(
        self,
        entity_name: str,
        key: str,
        data: Dict[str, Any]
    ) -> bool:
        """
        Update a single entity record

        Args:
            entity_name: Name of the data entity
            key: Entity key value
            data: Dictionary of fields to update

        Returns:
            True if successful, raises exception otherwise
        """
        url = f"{self.environment_url}/data/{entity_name}('{quote(key)}')"

        try:
            response = self.session.patch(
                url,
                headers=self.get_headers(),
                json=data
            )
            response.raise_for_status()
            logger.info(f"Successfully updated entity: {entity_name} with key: {key}")
            return True
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to update entity {entity_name}: {str(e)}")
            raise

    def update_batch(
        self,
        entity_name: str,
        updates: List[Dict[str, Any]]
    ) -> List[bool]:
        """
        Update multiple entity records

        Args:
            entity_name: Name of the data entity
            updates: List of dictionaries containing 'key' and 'data' fields

        Returns:
            List of success indicators for each update
        """
        results = []

        for update in updates:
            try:
                key = update.get('key')
                data = update.get('data')

                if not key or not data:
                    logger.warning(f"Skipping invalid update: {update}")
                    results.append(False)
                    continue

                success = self.update_entity(entity_name, key, data)
                results.append(success)
            except Exception as e:
                logger.error(f"Error updating record: {str(e)}")
                results.append(False)

        return results

    def create_entity(
        self,
        entity_name: str,
        data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Create a new entity record

        Args:
            entity_name: Name of the data entity
            data: Dictionary of field values

        Returns:
            Created entity data
        """
        url = f"{self.environment_url}/data/{entity_name}"

        try:
            response = self.session.post(
                url,
                headers=self.get_headers(),
                json=data
            )
            response.raise_for_status()
            logger.info(f"Successfully created entity in {entity_name}")
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to create entity in {entity_name}: {str(e)}")
            raise

    def delete_entity(
        self,
        entity_name: str,
        key: str
    ) -> bool:
        """
        Delete an entity record

        Args:
            entity_name: Name of the data entity
            key: Entity key value

        Returns:
            True if successful
        """
        url = f"{self.environment_url}/data/{entity_name}('{quote(key)}')"

        try:
            response = self.session.delete(url, headers=self.get_headers())
            response.raise_for_status()
            logger.info(f"Successfully deleted entity: {entity_name} with key: {key}")
            return True
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to delete entity {entity_name}: {str(e)}")
            raise


def main():
    """
    Example usage of D365ODataClient to update InterfaceBiztalkBroadcastlogEntity
    """

    # ============================================================================
    # CONFIGURATION - Update these with your credentials
    # ============================================================================

    # D365 Environment Configuration
    ENVIRONMENT_URL = "https://your-environment.dynamics.com"  # Your D365 URL
    
    # Azure AD Credentials (OAuth2) - Use this method
    CLIENT_ID = "your-client-id"
    CLIENT_SECRET = "your-client-secret"
    TENANT_ID = "your-tenant-id"

    # Alternative: Basic Authentication - Uncomment to use instead of OAuth2
    # USERNAME = "your-username@domain.onmicrosoft.com"
    # PASSWORD = "your-password"

    # Data Entity Name
    ENTITY_NAME = "InterfaceBiztalkBroadcastlogEntity"

    # ============================================================================
    # Initialize Client
    # ============================================================================

    try:
        client = D365ODataClient(
            environment_url=ENVIRONMENT_URL,
            client_id=CLIENT_ID,
            client_secret=CLIENT_SECRET,
            tenant_id=TENANT_ID
            # Uncomment the following for basic auth:
            # username=USERNAME,
            # password=PASSWORD
        )

        # ====================================================================
        # Example 1: Retrieve Entity Records
        # ====================================================================
        print("\n--- Example 1: Retrieving Entity Records ---")
        
        records = client.get_entities(
            entity_name=ENTITY_NAME,
            filter_query="startswith(BroadcastStatus, 'Pending')",
            select=['RecordId', 'BroadcastStatus', 'CreatedDateTime'],
            top=10
        )

        print(f"Retrieved {len(records)} records")
        for record in records:
            print(json.dumps(record, indent=2))

        # ====================================================================
        # Example 2: Update Single Record
        # ====================================================================
        print("\n--- Example 2: Updating Single Record ---")
        
        record_key = "12345"  # Replace with actual record key
        update_data = {
            "BroadcastStatus": "Processed",
            "ProcessedDateTime": "2025-01-15T10:30:00Z",
            "Comments": "Updated via OData API"
        }

        success = client.update_entity(
            entity_name=ENTITY_NAME,
            key=record_key,
            data=update_data
        )

        if success:
            print(f"Successfully updated record: {record_key}")

        # ====================================================================
        # Example 3: Batch Update Multiple Records
        # ====================================================================
        print("\n--- Example 3: Batch Updating Multiple Records ---")
        
        batch_updates = [
            {
                "key": "12345",
                "data": {
                    "BroadcastStatus": "Processed",
                    "ProcessedDateTime": "2025-01-15T10:30:00Z"
                }
            },
            {
                "key": "12346",
                "data": {
                    "BroadcastStatus": "Failed",
                    "ErrorMessage": "Network timeout"
                }
            },
            {
                "key": "12347",
                "data": {
                    "BroadcastStatus": "Retrying",
                    "RetryCount": 3
                }
            }
        ]

        results = client.update_batch(
            entity_name=ENTITY_NAME,
            updates=batch_updates
        )

        print(f"Batch update results: {results}")
        print(f"Successful updates: {sum(results)}/{len(results)}")

        # ====================================================================
        # Example 4: Get Single Record
        # ====================================================================
        print("\n--- Example 4: Retrieving Single Record ---")
        
        record = client.get_entity(
            entity_name=ENTITY_NAME,
            key="12345"
        )

        print(json.dumps(record, indent=2))

    except Exception as e:
        logger.error(f"An error occurred: {str(e)}")
        raise


if __name__ == "__main__":
    main()

"""
Docker API connector — thin wrapper around Docker Hub and Azure Container Registry APIs.
This module handles authentication, image listing, tag fetching, and manifest inspection.

Services:
- Docker Hub API: hub.docker.com/v2 (JWT authentication)
- Azure Container Registry: {acr}.azurecr.io (Basic auth)

No business logic here — only API calls and error handling.
"""

import os
import requests
import json
from typing import Optional, Dict, Any, List
from datetime import datetime, timezone
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class DockerHubConnector:
    """
    Connects to Docker Hub API (hub.docker.com/v2) and fetches image/tag data.
    
    Authentication: Uses JWT token obtained by authenticating with username/password.
    Base URL: https://hub.docker.com/v2
    Rate limit: 200 pulls per 6 hours (unauthenticated), higher for authenticated users
    """
    
    def __init__(self, username: Optional[str] = None, token: Optional[str] = None):
        """
        Initialize Docker Hub connector with auth credentials.
        
        Args:
            username: Docker Hub username (defaults to DOCKERHUB_USERNAME env var)
            token: Docker Hub access token (defaults to DOCKERHUB_TOKEN env var)
        """
        self.username = username or os.getenv("DOCKERHUB_USERNAME")
        self.token = token or os.getenv("DOCKERHUB_TOKEN")
        
        # Both are optional for read-only operations, but limited by rate limit
        self.base_url = "https://hub.docker.com/v2"
        self.jwt_token = None
        self.timeout = 10
        
        # Attempt to authenticate if credentials provided
        if self.username and self.token:
            self._authenticate()
    
    def _authenticate(self) -> bool:
        """
        Authenticate with Docker Hub and obtain JWT token.
        
        Returns:
            True if authentication successful, False otherwise
        """
        try:
            url = f"{self.base_url}/users/login"
            payload = {
                "username": self.username,
                "password": self.token,  # PAT is treated as password
            }
            
            response = requests.post(url, json=payload, timeout=self.timeout)
            
            if response.status_code == 200:
                data = response.json()
                self.jwt_token = data.get("token")
                return True
            else:
                print(f"⚠️  Docker Hub auth failed: {response.status_code}")
                return False
        except Exception as e:
            print(f"⚠️  Docker Hub auth error: {str(e)}")
            return False
    
    def _get_headers(self) -> Dict[str, str]:
        """
        Get request headers with JWT token if available.
        
        Returns:
            Dictionary with headers
        """
        headers = {
            "Accept": "application/json",
        }
        if self.jwt_token:
            headers["Authorization"] = f"Bearer {self.jwt_token}"
        return headers
    
    def _handle_error(self, response: requests.Response, context: str) -> Dict[str, Any]:
        """
        Handle API errors gracefully.
        
        Args:
            response: The response object from requests
            context: Description of what we were trying to do
        
        Returns:
            Dictionary with error information
        """
        try:
            if response.status_code == 401:
                return {"error": "Authentication failed — invalid Docker Hub credentials"}
            elif response.status_code == 404:
                return {"error": f"Not found — {context}"}
            elif response.status_code == 429:
                return {"error": "Rate limited — Docker Hub API quota exceeded"}
            else:
                error_data = response.json()
                message = error_data.get("message", "Unknown error")
                return {"error": f"Docker Hub API error: {message}"}
        except Exception:
            return {"error": f"Failed to {context} — HTTP {response.status_code}"}
    
    def get_repositories(self, namespace: str, per_page: int = 100) -> Dict[str, Any]:
        """
        Fetch repositories in a Docker Hub namespace (user or org).
        
        Args:
            namespace: Docker Hub namespace (username or org)
            per_page: Pagination size
        
        Returns:
            Dictionary with repositories list or error
        """
        try:
            url = f"{self.base_url}/repositories/{namespace}"
            response = requests.get(
                url,
                headers=self._get_headers(),
                params={"page_size": per_page},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, f"fetch repositories for {namespace}")
            
            data = response.json()
            repos = data.get("results", [])
            
            return {
                "repositories": [
                    {
                        "name": r.get("name"),
                        "full_name": f"{namespace}/{r.get('name')}",
                        "description": r.get("description"),
                        "url": r.get("repository_url"),
                        "pull_count": r.get("pull_count"),
                        "star_count": r.get("star_count"),
                        "is_private": r.get("is_private"),
                        "last_updated": r.get("last_updated"),
                    }
                    for r in repos
                ],
                "count": len(repos),
                "next": data.get("next"),
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching repositories"}
        except Exception as e:
            return {"error": f"Unexpected error fetching repositories: {str(e)}"}
    
    def get_tags(self, namespace: str, repo: str, per_page: int = 100) -> Dict[str, Any]:
        """
        Fetch image tags for a repository.
        
        Args:
            namespace: Docker Hub namespace (username or org)
            repo: Repository name
            per_page: Pagination size
        
        Returns:
            Dictionary with tags list or error
        """
        try:
            url = f"{self.base_url}/repositories/{namespace}/{repo}/tags"
            response = requests.get(
                url,
                headers=self._get_headers(),
                params={"page_size": per_page},
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, f"fetch tags for {namespace}/{repo}")
            
            data = response.json()
            tags = data.get("results", [])
            
            return {
                "tags": [
                    {
                        "name": t.get("name"),
                        "digest": t.get("images", [{}])[0].get("digest") if t.get("images") else None,
                        "size": t.get("images", [{}])[0].get("size") if t.get("images") else None,
                        "last_pushed": t.get("tag_last_pushed"),
                        "last_pulled": t.get("tag_last_pulled"),
                    }
                    for t in tags
                ],
                "count": len(tags),
                "repository": f"{namespace}/{repo}",
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching tags"}
        except Exception as e:
            return {"error": f"Unexpected error fetching tags: {str(e)}"}


class AzureContainerRegistryConnector:
    """
    Connects to Azure Container Registry API and fetches image/manifest data.
    
    Authentication: Uses Basic auth with registry name and access token.
    Base URL: https://{registry}.azurecr.io
    API: Docker V2 registry API (same as Docker Hub)
    """
    
    def __init__(
        self,
        registry_name: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
    ):
        """
        Initialize ACR connector with credentials.
        
        Args:
            registry_name: ACR registry name (defaults to ACR_NAME env var)
            username: ACR username (defaults to ACR_USERNAME env var)
            password: ACR password (defaults to ACR_PASSWORD env var)
        """
        self.registry_name = registry_name or os.getenv("ACR_NAME")
        self.username = username or os.getenv("ACR_USERNAME")
        self.password = password or os.getenv("ACR_PASSWORD")
        
        if not self.registry_name:
            raise ValueError("ACR_NAME environment variable not set")
        if not self.username or not self.password:
            raise ValueError("ACR_USERNAME or ACR_PASSWORD environment variables not set")
        
        self.base_url = f"https://{self.registry_name}.azurecr.io"
        
        # Create Basic auth header
        import base64
        auth_string = base64.b64encode(f"{self.username}:{self.password}".encode()).decode()
        self.headers = {
            "Authorization": f"Basic {auth_string}",
            "Content-Type": "application/json",
        }
        self.timeout = 10
    
    def _handle_error(self, response: requests.Response, context: str) -> Dict[str, Any]:
        """
        Handle API errors gracefully.
        
        Args:
            response: The response object from requests
            context: Description of what we were trying to do
        
        Returns:
            Dictionary with error information
        """
        try:
            if response.status_code == 401:
                return {"error": "Authentication failed — invalid ACR credentials"}
            elif response.status_code == 404:
                return {"error": f"Not found — {context}"}
            else:
                error_data = response.json()
                message = error_data.get("message", "Unknown error")
                return {"error": f"ACR API error: {message}"}
        except Exception:
            return {"error": f"Failed to {context} — HTTP {response.status_code}"}
    
    def get_repositories(self) -> Dict[str, Any]:
        """
        Fetch all repositories in the ACR registry.
        
        Returns:
            Dictionary with repositories list or error
        """
        try:
            url = f"{self.base_url}/v2/_catalog"
            response = requests.get(
                url,
                headers=self.headers,
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, "fetch repositories")
            
            data = response.json()
            repos = data.get("repositories") if data else None
            
            if repos is None:
                repos = []
            
            return {
                "repositories": [
                    {
                        "name": repo,
                        "full_name": f"{self.registry_name}.azurecr.io/{repo}",
                    }
                    for repo in repos
                ],
                "count": len(repos),
                "registry": self.registry_name,
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching repositories"}
        except Exception as e:
            return {"error": f"Unexpected error fetching repositories: {str(e)}"}
    
    def get_tags(self, repo: str) -> Dict[str, Any]:
        """
        Fetch all tags for a repository in ACR.
        
        Args:
            repo: Repository name (without registry prefix)
        
        Returns:
            Dictionary with tags list or error
        """
        try:
            url = f"{self.base_url}/v2/{repo}/tags/list"
            response = requests.get(
                url,
                headers=self.headers,
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, f"fetch tags for {repo}")
            
            data = response.json()
            tags = data.get("tags", [])
            
            return {
                "tags": tags,
                "count": len(tags),
                "repository": repo,
                "registry": self.registry_name,
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching tags"}
        except Exception as e:
            return {"error": f"Unexpected error fetching tags: {str(e)}"}
    
    def get_manifest(self, repo: str, tag: str) -> Dict[str, Any]:
        """
        Fetch manifest details for a specific image tag in ACR.
        
        Args:
            repo: Repository name
            tag: Tag name
        
        Returns:
            Dictionary with manifest data or error
        """
        try:
            url = f"{self.base_url}/v2/{repo}/manifests/{tag}"
            response = requests.get(
                url,
                headers={
                    **self.headers,
                    "Accept": "application/vnd.docker.distribution.manifest.v2+json",
                },
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                return self._handle_error(response, f"fetch manifest for {repo}:{tag}")
            
            data = response.json()
            
            return {
                "repository": repo,
                "tag": tag,
                "digest": response.headers.get("Docker-Content-Digest"),
                "schema_version": data.get("schemaVersion"),
                "media_type": data.get("mediaType"),
                "config": data.get("config", {}),
                "layers_count": len(data.get("layers", [])),
                "registry": self.registry_name,
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching manifest"}
        except Exception as e:
            return {"error": f"Unexpected error fetching manifest: {str(e)}"}
    
    def get_image_attributes(self, repo: str, tag: str) -> Dict[str, Any]:
        """
        Fetch image attributes (created date, size, etc.) from ACR.
        
        Uses the Azure Management API to get more detailed info than Docker V2 API.
        
        Args:
            repo: Repository name
            tag: Tag name
        
        Returns:
            Dictionary with image attributes or error
        """
        try:
            # ACR metadata endpoint
            url = f"{self.base_url}/acr/v1/{repo}"
            response = requests.get(
                url,
                headers={
                    **self.headers,
                    "Accept": "application/json",
                },
                params={"n": tag},
                timeout=self.timeout
            )
            
            if response.status_code == 404:
                # This endpoint may not exist, return data from manifest instead
                return {"note": "Image attributes not available via ACR metadata endpoint"}
            
            if response.status_code != 200:
                return self._handle_error(response, f"fetch attributes for {repo}:{tag}")
            
            data = response.json()
            
            return {
                "repository": repo,
                "tag": tag,
                "data": data,
                "registry": self.registry_name,
            }
        except requests.exceptions.Timeout:
            return {"error": "Request timed out fetching image attributes"}
        except Exception as e:
            return {"error": f"Unexpected error fetching image attributes: {str(e)}"}


if __name__ == "__main__":
    """
    Test block — run locally to verify Docker connectors work.
    
    Usage: python connectors/docker.py
    """
    print("=" * 60)
    print("Testing Docker Connectors")
    print("=" * 60)
    
    # Test Docker Hub
    print("\n[DOCKER HUB]")
    try:
        hub = DockerHubConnector()
        
        print(f"\n1. Testing Docker Hub authentication")
        if hub.jwt_token:
            print(f"   ✓ Authenticated successfully")
        else:
            print(f"   ℹ️  No JWT token (read-only mode, limited by rate limits)")
        
        print(f"\n2. Fetching public repos")
        repos = hub.get_repositories("library", per_page=10)
        if "error" not in repos:
            print(f"   ✓ Found {repos.get('count')} repos")
            for r in repos.get("repositories", [])[:3]:
                print(f"     - {r.get('full_name')}: {r.get('pull_count')} pulls")
        else:
            print(f"   ✗ Error: {repos.get('error')}")
        
        print(f"\n3. Fetching tags for 'library/python'")
        tags = hub.get_tags("library", "python", per_page=10)
        if "error" not in tags:
            print(f"   ✓ Found {tags.get('count')} tags")
            for t in tags.get("tags", [])[:5]:
                print(f"     - {t.get('name')} (pushed: {t.get('last_pushed')})")
        else:
            print(f"   ✗ Error: {tags.get('error')}")
    
    except Exception as e:
        print(f"❌ Docker Hub test error: {e}")
    
    # Test Azure Container Registry
    print("\n\n[AZURE CONTAINER REGISTRY]")
    try:
        acr = AzureContainerRegistryConnector()
        
        print(f"\n1. Testing ACR authentication")
        print(f"   ✓ Registry: {acr.registry_name}.azurecr.io")
        
        print(f"\n2. Fetching repositories")
        repos = acr.get_repositories()
        if "error" not in repos:
            print(f"   ✓ Found {repos.get('count')} repositories")
            if repos.get("count") > 0:
                for r in repos.get("repositories", []):
                    print(f"     - {r.get('name')}")
                
                # Test tags on first repo
                first_repo = repos.get("repositories", [{}])[0].get("name")
                
                print(f"\n3. Fetching tags for '{first_repo}'")
                tags = acr.get_tags(first_repo)
                if "error" not in tags:
                    print(f"   ✓ Found {tags.get('count')} tags")
                    for tag in tags.get("tags", [])[:5]:
                        print(f"     - {tag}")
                else:
                    print(f"   ✗ Error: {tags.get('error')}")
                
                # Test manifest on first tag
                if tags.get("count") > 0:
                    first_tag = tags.get("tags", [None])[0]
                    
                    print(f"\n4. Fetching manifest for '{first_repo}:{first_tag}'")
                    manifest = acr.get_manifest(first_repo, first_tag)
                    if "error" not in manifest:
                        print(f"   ✓ Digest: {manifest.get('digest')[:20]}...")
                        print(f"   ✓ Layers: {manifest.get('layers_count')}")
                    else:
                        print(f"   ✗ Error: {manifest.get('error')}")
            else:
                print(f"   ℹ️  Registry is empty")
        else:
            print(f"   ✗ Error: {repos.get('error')}")
    
    except ValueError as e:
        print(f"❌ Configuration error: {e}")
    except Exception as e:
        print(f"❌ ACR test error: {e}")
    
    print("\n" + "=" * 60)
    print("Docker Connectors Tests Complete")
    print("=" * 60)

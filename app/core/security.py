from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import os

# 1. Initialize the FastAPI Security Scheme
security = HTTPBearer()

# In a real enterprise app, this token would be verified via JWT. 
# For Day 4 setup, using a static secret token for simplicity.
API_SECRET_TOKEN = os.getenv("API_SECRET_TOKEN", "super-secret-dev-token")

# 2. Build the Security Dependency
def verify_bearer_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    """
    This function intercepts the request and extracts the Bearer token.
    If the token is invalid, it throws a 401 error.
    If valid, it returns the user's ID or tenant info.
    """
    # credentials.credentials contains the actual string token the user sent
    token = credentials.credentials
    
    if token != API_SECRET_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # In a full implementation, you would decode the JWT here to get the real user_id.
    # For now, we return a mock user ID if they pass the security check.
    return "mock_user_12345"
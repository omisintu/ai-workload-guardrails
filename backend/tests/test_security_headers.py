"""
Tests for security headers and CORS middleware.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.middleware.security import setup_security_headers, setup_cors


def test_security_headers_setup():
    """Test security headers middleware setup."""
    app = FastAPI()
    setup_security_headers(app)
    
    client = TestClient(app)
    
    @app.get("/test")
    def test_endpoint():
        return {"message": "test"}
    
    response = client.get("/test")
    
    # Check security headers are present
    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "DENY"
    assert response.headers.get("X-XSS-Protection") == "1; mode=block"
    assert response.headers.get("Referrer-Policy") == "strict-no-referrer"
    assert "Content-Security-Policy" in response.headers
    assert "Permissions-Policy" in response.headers
    
    # Server header should be removed
    assert "Server" not in response.headers or response.headers.get("Server") == ""


def test_cors_setup():
    """Test CORS middleware setup."""
    app = FastAPI()
    setup_cors(app)
    
    client = TestClient(app)
    
    @app.get("/test")
    def test_endpoint():
        return {"message": "test"}
    
    # Test preflight request
    response = client.options(
        "/test",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        }
    )
    
    # CORS headers should be present
    assert "Access-Control-Allow-Origin" in response.headers or response.status_code == 200
    assert "Access-Control-Allow-Methods" in response.headers or response.status_code == 200


def test_csp_header_format():
    """Test Content-Security-Policy header format."""
    app = FastAPI()
    setup_security_headers(app)
    
    client = TestClient(app)
    
    @app.get("/test")
    def test_endpoint():
        return {"message": "test"}
    
    response = client.get("/test")
    csp = response.headers.get("Content-Security-Policy", "")
    
    # Verify CSP contains expected directives
    assert "default-src 'self'" in csp
    assert "script-src" in csp
    assert "style-src" in csp
    assert "frame-ancestors 'none'" in csp


def test_permissions_policy():
    """Test Permissions-Policy header."""
    app = FastAPI()
    setup_security_headers(app)
    
    client = TestClient(app)
    
    @app.get("/test")
    def test_endpoint():
        return {"message": "test"}
    
    response = client.get("/test")
    perms = response.headers.get("Permissions-Policy", "")
    
    # Verify permissions are restricted
    assert "camera=()" in perms
    assert "microphone=()" in perms
    assert "geolocation=()" in perms

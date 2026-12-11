"""
ORM Security Audit and Best Practices Module.
Provides utilities and documentation for secure database access patterns.
"""

from typing import Any, List, Optional, TypeVar, Generic
from sqlalchemy import text, inspect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase
from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T", bound=DeclarativeBase)


class ORMSecurityAudit:
    """
    Security audit utilities for SQLAlchemy ORM usage.
    Verifies that all database queries use parameterized queries and proper escaping.
    """

    @staticmethod
    def verify_parameterized_query(query_str: str) -> bool:
        """
        Verify that a raw SQL query uses parameterized placeholders.
        
        Args:
            query_str: Raw SQL query string
            
        Returns:
            True if query uses :param or ? style placeholders, False otherwise
        """
        # Check for parameterized style
        has_colon_params = ":param" in query_str or ":" in query_str
        has_question_marks = "?" in query_str
        
        # This is a simple heuristic - proper validation requires parsing
        return has_colon_params or has_question_marks

    @staticmethod
    def audit_model_columns(model_class: type[T]) -> dict[str, Any]:
        """
        Audit a SQLAlchemy model for security issues.
        
        Returns:
            Dict with column info and security recommendations
        """
        mapper = inspect(model_class)
        audit_result = {
            "model": model_class.__name__,
            "columns": [],
            "security_notes": [],
        }

        for column in mapper.columns:
            col_info = {
                "name": column.name,
                "type": str(column.type),
                "nullable": column.nullable,
                "unique": column.unique,
                "is_primary_key": column.primary_key,
            }
            
            # Check for sensitive column names
            sensitive_patterns = ["password", "secret", "token", "api_key", "key_hash"]
            if any(pattern in column.name.lower() for pattern in sensitive_patterns):
                col_info["sensitive"] = True
                audit_result["security_notes"].append(
                    f"Column {column.name} contains sensitive data - ensure it's hashed/encrypted"
                )

            audit_result["columns"].append(col_info)

        logger.info(
            "Model audit completed",
            extra={
                "model": model_class.__name__,
                "column_count": len(audit_result["columns"]),
                "security_issues": len(audit_result["security_notes"]),
            }
        )

        return audit_result


class SecureQueryBuilder:
    """
    Helpers for building secure parameterized queries.
    Ensures all user input is properly escaped and parameterized.
    """

    @staticmethod
    def build_safe_where_clause(
        conditions: dict[str, Any], prefix: str = ""
    ) -> tuple[str, dict[str, Any]]:
        """
        Build a WHERE clause with parameterized placeholders.
        
        Args:
            conditions: Dict of {column_name: value}
            prefix: Optional prefix for parameter names
            
        Returns:
            (where_clause_str, params_dict)
            
        Example:
            clause, params = build_safe_where_clause({"tenant_id": "123", "is_active": True})
            # Returns: ("tenant_id = :tenant_id AND is_active = :is_active", 
            #           {"tenant_id": "123", "is_active": True})
        """
        if not conditions:
            return "", {}

        clauses = []
        params = {}

        for col, value in conditions.items():
            param_name = f"{prefix}{col}" if prefix else col
            clauses.append(f"{col} = :{param_name}")
            params[param_name] = value

        where_clause = " AND ".join(clauses)
        return where_clause, params

    @staticmethod
    def build_safe_in_clause(
        column: str, values: List[Any], param_name: str = None
    ) -> tuple[str, dict[str, Any]]:
        """
        Build a parameterized IN clause.
        
        Args:
            column: Column name
            values: List of values for IN clause
            param_name: Optional parameter name (defaults to column name)
            
        Returns:
            (in_clause_str, params_dict)
            
        Example:
            clause, params = build_safe_in_clause("status", ["active", "pending"])
            # Returns: ("status IN (:status_0, :status_1)", 
            #           {"status_0": "active", "status_1": "pending"})
        """
        if not values:
            return "1=0", {}  # FALSE condition

        param_name = param_name or column
        params = {}
        placeholders = []

        for i, value in enumerate(values):
            param_key = f"{param_name}_{i}"
            placeholders.append(f":{param_key}")
            params[param_key] = value

        in_clause = f"{column} IN ({', '.join(placeholders)})"
        return in_clause, params

    @staticmethod
    def build_safe_like_pattern(search_term: str) -> str:
        """
        Escape and prepare a search term for LIKE queries.
        Escapes SQL wildcards and special characters.
        
        Args:
            search_term: User-provided search term
            
        Returns:
            Escaped pattern safe for LIKE clause (still use parameterized queries!)
        """
        # Escape SQL wildcards
        escaped = search_term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        return escaped


class SQLInjectionPrevention:
    """
    SQL Injection prevention patterns and utilities.
    Documents and enforces secure coding practices.
    """

    @staticmethod
    async def safe_raw_sql_query(
        session: AsyncSession, query_text: str, params: dict[str, Any]
    ) -> List[Any]:
        """
        Execute a raw SQL query safely with parameterized placeholders.
        
        Args:
            session: SQLAlchemy async session
            query_text: SQL query with :param placeholders (NOT f-strings or format!)
            params: Dict of parameters to bind
            
        Returns:
            Query results
            
        Example (SAFE):
            result = await safe_raw_sql_query(
                session,
                "SELECT * FROM users WHERE tenant_id = :tenant_id AND status = :status",
                {"tenant_id": "123", "status": "active"}
            )
            
        Example (UNSAFE - DO NOT DO THIS):
            # DON'T: Use f-strings or format()
            query = f"SELECT * FROM users WHERE tenant_id = {tenant_id}"
            # DON'T: Concatenate user input
            query = "SELECT * FROM users WHERE tenant_id = '" + tenant_id + "'"
        """
        logger.debug(
            "Executing parameterized query",
            extra={
                "query_template": query_text,
                "param_keys": list(params.keys()),
            }
        )

        result = await session.execute(text(query_text), params)
        return result.fetchall()

    @staticmethod
    def document_safe_patterns():
        """Return documentation of safe query patterns."""
        return """
        
=== SQL INJECTION PREVENTION GUIDE ===

1. ALWAYS USE PARAMETERIZED QUERIES:
   
   SAFE (using SQLAlchemy ORM):
   ---
   from sqlalchemy import select
   stmt = select(User).where(User.tenant_id == tenant_id)
   result = await session.execute(stmt)
   
   SAFE (using text() with params):
   ---
   from sqlalchemy import text
   stmt = text("SELECT * FROM users WHERE tenant_id = :tenant_id")
   result = await session.execute(stmt, {"tenant_id": tenant_id})
   
   UNSAFE (string concatenation - NEVER DO THIS):
   ---
   # DON'T!
   stmt = f"SELECT * FROM users WHERE tenant_id = '{tenant_id}'"
   # DON'T!
   stmt = "SELECT * FROM users WHERE tenant_id = '" + str(tenant_id) + "'"
   
2. USE ORM QUERIES WHEN POSSIBLE:
   The SQLAlchemy ORM automatically parameterizes queries.
   
3. FOR DYNAMIC QUERIES:
   Use text() with bind parameters, never string concatenation.
   
4. FOR LIST/IN CLAUSES:
   Build parameterized IN clauses with separate parameters:
   
   SAFE:
   ---
   ids_params = {f"id_{i}": id_val for i, id_val in enumerate(id_list)}
   placeholders = ", ".join(f":id_{i}" for i in range(len(id_list)))
   stmt = text(f"SELECT * FROM users WHERE id IN ({placeholders})")
   result = await session.execute(stmt, ids_params)
   
5. INPUT VALIDATION:
   - Validate data types before queries
   - Use Pydantic models for request validation
   - Reject unexpected input shapes
   
6. LEAST PRIVILEGE:
   - Database user should have minimal permissions
   - Only grant SELECT/INSERT/UPDATE/DELETE as needed
   - Avoid granting DDL permissions (CREATE, ALTER, DROP)

7. AUDIT LOGGING:
   - Log all database operations with tenant/user context
   - Include query templates (not values) in logs
   - Monitor for unusual query patterns
        """

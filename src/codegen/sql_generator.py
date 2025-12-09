"""SQL code generation using LLM."""

import re
import sqlparse
from typing import Dict, List, Optional

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from src.config import config


class SQLGenerator:
    """Generate SQL transformations using LLM."""

    def __init__(self):
        self.llm = ChatOpenAI(
            model=config.openrouter.model,
            api_key=config.openrouter.api_key,
            base_url=config.openrouter.base_url,
            temperature=0.1,  # Lower temperature for code generation
            max_tokens=2000,
        )

        self.generation_prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """You are an expert SQL developer. Generate SQL queries based on requirements.

Rules:
1. Generate valid, executable SQL (DuckDB dialect)
2. Use clear, readable formatting
3. Add comments to explain complex logic
4. Optimize for performance
5. ONLY return the SQL query, no explanations or markdown

Common patterns:
- Deduplication: ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)
- Aggregation: GROUP BY with appropriate aggregate functions
- Data cleaning: COALESCE, NULLIF, CASE WHEN
- Joins: Use appropriate join types (INNER, LEFT, etc.)""",
                ),
                ("human", "{requirement}"),
            ]
        )

    def generate(
        self,
        requirement: str,
        table_name: str,
        schema: Optional[Dict[str, str]] = None,
    ) -> str:
        """
        Generate SQL based on natural language requirement.

        Args:
            requirement: Natural language description of what to do
            table_name: Name of the table to query
            schema: Optional schema dict (column_name -> type)

        Returns:
            Generated SQL query
        """
        # Build context with schema if available
        context = f"Table: {table_name}\n"
        if schema:
            context += "Schema:\n"
            for col, dtype in schema.items():
                context += f"  - {col}: {dtype}\n"
        context += f"\nRequirement: {requirement}"

        try:
            chain = self.generation_prompt | self.llm
            response = chain.invoke({"requirement": context})

            sql = response.content.strip()

            # Clean up the response (remove markdown code blocks if present)
            sql = self._clean_sql(sql)

            # Format the SQL
            sql = sqlparse.format(
                sql,
                reindent=True,
                keyword_case="upper",
            )

            return sql

        except Exception as e:
            raise RuntimeError(f"Failed to generate SQL: {e}")

    def generate_deduplication_sql(self, table_name: str, key_columns: List[str]) -> str:
        """Generate SQL for deduplication using template."""
        key_cols = ", ".join(key_columns)
        sql = f"""
WITH ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY {key_cols}
               ORDER BY (SELECT NULL)  -- Add your ordering logic here
           ) AS rn
    FROM {table_name}
)
SELECT * EXCEPT(rn)
FROM ranked
WHERE rn = 1
"""
        return sqlparse.format(sql, reindent=True, keyword_case="upper")

    def generate_aggregation_sql(
        self,
        table_name: str,
        group_by_columns: List[str],
        aggregations: Dict[str, str],
    ) -> str:
        """
        Generate SQL for aggregation using template.

        Args:
            table_name: Table name
            group_by_columns: Columns to group by
            aggregations: Dict of {column: agg_function} e.g. {"revenue": "SUM", "orders": "COUNT"}
        """
        group_cols = ", ".join(group_by_columns)
        agg_exprs = [f"{func}({col}) AS {col}_{func.lower()}" for col, func in aggregations.items()]
        agg_str = ",\n       ".join(agg_exprs)

        sql = f"""
SELECT {group_cols},
       {agg_str}
FROM {table_name}
GROUP BY {group_cols}
"""
        return sqlparse.format(sql, reindent=True, keyword_case="upper")

    def generate_null_handling_sql(
        self,
        table_name: str,
        column_defaults: Dict[str, str],
    ) -> str:
        """
        Generate SQL for null handling.

        Args:
            table_name: Table name
            column_defaults: Dict of {column: default_value}
        """
        select_exprs = []
        for col, default in column_defaults.items():
            select_exprs.append(f"COALESCE({col}, {default}) AS {col}")

        select_str = ",\n       ".join(select_exprs)

        sql = f"""
SELECT {select_str}
FROM {table_name}
"""
        return sqlparse.format(sql, reindent=True, keyword_case="upper")

    def _clean_sql(self, sql: str) -> str:
        """Clean SQL from LLM response."""
        # Remove markdown code blocks
        sql = re.sub(r"```sql\n?", "", sql)
        sql = re.sub(r"```\n?", "", sql)

        # Remove leading/trailing whitespace
        sql = sql.strip()

        return sql

    def validate_sql(self, sql: str) -> tuple[bool, Optional[str]]:
        """
        Validate SQL syntax.

        Returns:
            (is_valid, error_message)
        """
        try:
            # Parse the SQL
            parsed = sqlparse.parse(sql)

            if not parsed:
                return False, "Empty or invalid SQL"

            # Check for dangerous operations
            sql_upper = sql.upper()
            dangerous_keywords = ["DROP", "DELETE", "TRUNCATE", "ALTER"]

            for keyword in dangerous_keywords:
                if keyword in sql_upper:
                    return False, f"Dangerous operation detected: {keyword}"

            return True, None

        except Exception as e:
            return False, str(e)

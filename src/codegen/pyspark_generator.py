"""PySpark code generation using LLM."""

import re
from typing import Dict, List, Optional

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from src.config import config


class PySparkGenerator:
    """Generate PySpark transformations using LLM."""

    def __init__(self):
        self.llm = ChatOpenAI(
            model=config.openrouter.model,
            api_key=config.openrouter.api_key,
            base_url=config.openrouter.base_url,
            temperature=0.1,
            max_tokens=2000,
        )

        self.generation_prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """You are an expert PySpark developer. Generate PySpark DataFrame transformation code.

Rules:
1. Generate valid, executable PySpark code
2. Use PySpark DataFrame API (not RDD)
3. Include necessary imports
4. Add comments for complex operations
5. Optimize for performance (use broadcast joins when appropriate)
6. ONLY return Python code, no explanations or markdown

Assume:
- Input DataFrame is named 'df'
- Return transformed DataFrame as 'result_df'
- Spark session is available as 'spark'

Common patterns:
- Filtering: df.filter(col("column") > value)
- Aggregation: df.groupBy("column").agg(...)
- Joins: df1.join(df2, on="key", how="inner")
- Window functions: Window.partitionBy(...).orderBy(...)""",
                ),
                ("human", "{requirement}"),
            ]
        )

    def generate(
        self,
        requirement: str,
        schema: Optional[Dict[str, str]] = None,
    ) -> str:
        """
        Generate PySpark code based on requirement.

        Args:
            requirement: Natural language description
            schema: Optional schema dict

        Returns:
            Generated PySpark code
        """
        context = "Requirement: " + requirement
        if schema:
            context += "\n\nInput DataFrame schema:\n"
            for col, dtype in schema.items():
                context += f"  - {col}: {dtype}\n"

        try:
            chain = self.generation_prompt | self.llm
            response = chain.invoke({"requirement": context})

            code = response.content.strip()

            # Clean up the response
            code = self._clean_code(code)

            return code

        except Exception as e:
            raise RuntimeError(f"Failed to generate PySpark code: {e}")

    def generate_deduplication_code(self, key_columns: List[str]) -> str:
        """Generate PySpark code for deduplication."""
        key_cols_str = ", ".join([f'"{col}"' for col in key_columns])

        code = f"""
from pyspark.sql import Window
from pyspark.sql.functions import row_number

# Deduplicate based on key columns: {', '.join(key_columns)}
window_spec = Window.partitionBy({key_cols_str}).orderBy(monotonically_increasing_id())
result_df = df.withColumn("_row_num", row_number().over(window_spec)) \\
              .filter(col("_row_num") == 1) \\
              .drop("_row_num")
"""
        return code.strip()

    def generate_aggregation_code(
        self,
        group_by_columns: List[str],
        aggregations: Dict[str, str],
    ) -> str:
        """
        Generate PySpark aggregation code.

        Args:
            group_by_columns: Columns to group by
            aggregations: Dict of {column: agg_function}
        """
        group_cols_str = ", ".join([f'"{col}"' for col in group_by_columns])
        agg_exprs = [f'{func.lower()}("{col}").alias("{col}_{func.lower()}")' for col, func in aggregations.items()]
        agg_str = ",\n    ".join(agg_exprs)

        code = f"""
from pyspark.sql.functions import sum, count, avg, min, max

result_df = df.groupBy({group_cols_str}).agg(
    {agg_str}
)
"""
        return code.strip()

    def generate_null_handling_code(self, column_defaults: Dict[str, str]) -> str:
        """Generate PySpark code for null handling."""
        fill_exprs = []
        for col, default in column_defaults.items():
            fill_exprs.append(f'    coalesce(col("{col}"), lit({default})).alias("{col}")')

        fill_str = ",\n".join(fill_exprs)

        code = f"""
from pyspark.sql.functions import coalesce, lit

result_df = df.select(
{fill_str}
)
"""
        return code.strip()

    def _clean_code(self, code: str) -> str:
        """Clean code from LLM response."""
        # Remove markdown code blocks
        code = re.sub(r"```python\n?", "", code)
        code = re.sub(r"```\n?", "", code)

        # Remove leading/trailing whitespace
        code = code.strip()

        return code

    def validate_code(self, code: str) -> tuple[bool, Optional[str]]:
        """
        Validate PySpark code (basic syntax check).

        Returns:
            (is_valid, error_message)
        """
        try:
            # Try to compile the code
            compile(code, "<string>", "exec")

            # Check for dangerous operations
            dangerous_patterns = [
                r"os\.system",
                r"subprocess\.",
                r"eval\(",
                r"exec\(",
                r"__import__",
            ]

            for pattern in dangerous_patterns:
                if re.search(pattern, code):
                    return False, f"Dangerous operation detected: {pattern}"

            return True, None

        except SyntaxError as e:
            return False, f"Syntax error: {e}"
        except Exception as e:
            return False, str(e)

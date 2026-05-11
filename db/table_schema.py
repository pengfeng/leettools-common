import typing
from abc import ABC, abstractmethod
from enum import Enum
from types import UnionType
from typing import Any, ClassVar, get_args, get_origin

from pydantic import BaseModel

from leettools.common import exceptions
from leettools.common.logging import logger


def base_pydantic_type_to_db_type(field_type: type, field_name: str | None) -> str:
    """
    Maps basic Pydantic field types to DB column types, currently using DuckDB type notations.
    """
    origin = get_origin(field_type)
    args = get_args(field_type)
    if origin:
        if origin is typing.Union or origin is UnionType:
            # Check if one of the types is NoneType (Optional)
            non_none_types = [arg for arg in args if arg is not type(None)]
            types_str = [str(arg).lower() for arg in non_none_types]
            if any("list" in t or "dict" in t for t in types_str):
                duckdb_type = "JSON"
            else:
                # we may need to handle more complex union types in the future
                # we already do in property_io.py
                if len(non_none_types) > 1:
                    logger().warning(f"Union type with multiple types not supported: {field_type}")
                # Recursively process the first non-None type
                duckdb_type = base_pydantic_type_to_db_type(non_none_types[0], field_name)
        elif origin is list:
            duckdb_type = "JSON"  # Lists are represented as JSON in DuckDB
        elif origin is dict:
            duckdb_type = "JSON"  # Dicts are represented as JSON in DuckDB
        else:
            logger().warning(
                f"[base_pydantic_type_to_db_type]Unknown origin type: {origin}, using VARCHAR"
            )
            duckdb_type = "VARCHAR"  # Default to VARCHAR
    else:
        # Check if it's a Pydantic model
        try:
            if isinstance(field_type, type) and issubclass(field_type, BaseModel):
                duckdb_type = "JSON"  # Pydantic models are stored as JSON
                return duckdb_type
        except TypeError:
            # issubclass raises TypeError if field_type is not a class
            pass

        # Check if it's an Enum
        try:
            if isinstance(field_type, type) and issubclass(field_type, Enum):
                duckdb_type = "VARCHAR"  # Enums are stored as VARCHAR
                return duckdb_type
        except TypeError:
            # issubclass raises TypeError if field_type is not a class
            pass

        if "str" in str(field_type).lower():
            duckdb_type = "VARCHAR"
        elif "int" in str(field_type).lower():
            if field_name and ("_in_ms" in field_name.lower() or "_in_ns" in field_name.lower()):
                duckdb_type = "UINT64"  # hack to handle millisecond and nanosecond timestamps
            else:
                duckdb_type = "INTEGER"
        elif "float" in str(field_type).lower():
            duckdb_type = "DOUBLE"
        elif "bool" in str(field_type).lower():
            duckdb_type = "BOOLEAN"
        elif "datetime" in str(field_type).lower():
            duckdb_type = "TIMESTAMP"
        else:
            logger().warning(
                f"[base_pydantic_type_to_db_type]Unknown field type: {field_type}, using VARCHAR"
            )
            duckdb_type = "VARCHAR"  # Default to VARCHAR
    return duckdb_type


def pydantic_to_db_schema(pydantic_model: type[BaseModel]) -> dict[str, str]:
    """
    Generate base column definitions from a Pydantic model.

    This is a helper method that subclasses can use in their get_base_columns()
    implementation to avoid manual field mapping. The Pydantic model should be
    decorated with @add_fieldname_constants.

    Supports the following metadata in Field(json_schema_extra={}):
    - db_type: str - Override the automatically detected DB type
    - primary_key: bool - Adds PRIMARY KEY constraint
    - not_null: bool - Adds NOT NULL constraint
    - default: str|bool|int|float - Adds DEFAULT constraint
    - use_text: bool - Uses TEXT instead of VARCHAR for string fields
    - index: bool - Marks field for indexing (tracked but not added to column definition)

    Args:
        pydantic_model: The Pydantic model class decorated with @add_fieldname_constants

    Returns:
        Dictionary mapping column names to DB type definitions with constraints
    """
    logger().noop(
        f"Converting Pydantic model to DB schema, using duckdb notations for now: {pydantic_model.__name__}",
        noop_lvl=3,
    )
    logger().noop(f"Pydantic model schema: {pydantic_model.model_json_schema()}", noop_lvl=3)
    db_fields = {}
    primary_key_fields = []

    for field_name, field_info in pydantic_model.model_fields.items():
        field_type = field_info.annotation
        field_metadata = field_info.json_schema_extra or {}
        if field_type is None:
            raise exceptions.UnexpectedCaseException(
                f"Field has not type annotations: model {pydantic_model.__name__}, field {field_name}"
            )

        # Check for db_type override in metadata
        db_type = field_metadata.get("db_type")
        if db_type is None:
            db_type = base_pydantic_type_to_db_type(field_type, field_name)

        # Apply metadata customizations
        if field_metadata.get("use_text", False) and db_type == "VARCHAR":
            db_type = "TEXT"

        # Build constraints (excluding PRIMARY KEY - handled separately below)
        constraints = []
        if field_metadata.get("primary_key", False):
            primary_key_fields.append(field_name)
        if field_metadata.get("not_null", False):
            constraints.append("NOT NULL")

        default_val = field_metadata.get("default", None)
        if default_val is not None:
            if isinstance(default_val, bool):
                constraints.append(f"DEFAULT {str(default_val).upper()}")
            elif isinstance(default_val, str):
                constraints.append(f"DEFAULT {default_val}")
            else:
                constraints.append(f"DEFAULT {default_val}")

        # Combine type and constraints
        if constraints:
            db_type = f"{db_type} {' '.join(constraints)}"

        db_fields[field_name] = db_type

    # Add composite PRIMARY KEY constraint if there are primary key fields
    if primary_key_fields:
        db_fields["PRIMARY KEY"] = f"({', '.join(primary_key_fields)})"

    return db_fields


def get_primary_key_fields(pydantic_model: type[BaseModel]) -> list[str]:
    """
    Extracts the list of primary key field names from a Pydantic model.

    Args:
    - pydantic_model (BaseModel): The Pydantic model to extract primary keys from.

    Returns:
    - list[str]: List of field names marked as primary keys.
    """
    primary_key_fields = []

    for field_name, field_info in pydantic_model.model_fields.items():
        field_metadata = field_info.json_schema_extra or {}
        if field_metadata.get("primary_key", False):
            primary_key_fields.append(field_name)

    return primary_key_fields


class AbstractTableSchema(ABC):
    TABLE_NAME: ClassVar[str]
    DB_MODEL_CLASS: ClassVar[type[BaseModel]]

    @classmethod
    @abstractmethod
    def get_schema(cls) -> dict[str, Any]:
        """
        Get db-specifc column definitions, usually converting the results of get_base_columns
        to the specific DB dialect.

        Returns:
            Dictionary mapping column names to DB data types
        """
        pass

    @classmethod
    def get_base_columns(cls) -> dict[str, str]:
        """
        Get base column definitions shared across different DB implementations.

        Right now underneath we are using the duckdb common type definitions to simplify things.

        The key is the column name, the value is a common DB type definition string.

        Returns:
            Dictionary mapping column names to DB data types
        """
        return pydantic_to_db_schema(cls.DB_MODEL_CLASS)

    @classmethod
    def get_indexes(cls) -> dict[str, str]:
        """
        Get index definitions for the table.

        Returns:
            Dictionary mapping index names to DuckDB index creation statements
        """
        return {}

    @classmethod
    def get_constraints(cls) -> dict[str, str]:
        """
        Get constraint definitions for the table.

        Returns:
            Dictionary mapping constraint names to DuckDB constraint statements
        """
        return {}

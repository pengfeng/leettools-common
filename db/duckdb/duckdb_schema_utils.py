import json
from datetime import datetime
from typing import Any, Union, get_args, get_origin

from pydantic import BaseModel, Field

from leettools.common.db.table_schema import pydantic_to_db_schema
from leettools.common.logging import logger
from leettools.common.utils import time_utils
from leettools.common.utils.obj_utils import TypeVar_BaseModel


def duckdb_data_to_pydantic_obj(data: dict[str, Any], pydantic_model: type[BaseModel]) -> BaseModel:
    """
    Check the field type of each key in the data and convert the value to the appropriate type.
    Then use model_validate() to create a Pydantic object.

    Args:
    - data (Dict[str, Any]): The data to convert.
    - pydantic_model (TypeVar_BaseModel): The Pydantic model to use.
    """
    for key, value in data.items():
        field_info = pydantic_model.model_fields.get(key)
        if field_info is None:
            logger().warning(f"Field {key} not found in Pydantic model")
            continue

        field_type = field_info.annotation
        origin = get_origin(field_type)
        args = get_args(field_type)

        # print(
        #     f"field_name: {key}, field_type: {field_type}, origin: {origin}, args: {args}"
        # )

        def base_type_conversion(field_type, value):
            if "list" in str(field_type).lower():
                if value is None:
                    data[key] = []
                else:
                    data[key] = json.loads(value)
            elif "dict" in str(field_type).lower():
                if value is None:
                    data[key] = {}
                else:
                    data[key] = json.loads(value)
            elif "str" in str(field_type).lower():
                if value is None:
                    data[key] = None
                else:
                    data[key] = str(value)
            elif "uint64" in str(field_type).lower():
                if value is None:
                    data[key] = None
                else:
                    data[key] = int(value)
            elif "int" in str(field_type).lower():
                if value is None:
                    data[key] = None
                else:
                    data[key] = int(value)
            elif "float" in str(field_type).lower():
                if value is None:
                    data[key] = None
                else:
                    data[key] = float(value)
            elif "bool" in str(field_type).lower():
                if value is None:
                    data[key] = None
                else:
                    data[key] = bool(value)
            elif "datetime" in str(field_type).lower():
                if value is None:
                    data[key] = None
                elif type(value) is str:
                    data[key] = time_utils.datetime_from_timestamp_in_ms()
                elif type(value) is datetime:
                    data[key] = value
                else:
                    logger().warning(f"Unknown datetime format: {value}")
                    data[key] = value
            else:
                logger().warning(f"Unknown field type: {field_type}, using string")
                data[key] = str(value)

        if origin is Union:
            # Check if one of the types is NoneType (Optional)
            real_args = [arg for arg in args if arg is not type(None)]
            types = [str(arg).lower() for arg in real_args]
            if any("list" in t or "dict" in t for t in types):
                if value is None:
                    data[key] = None
                else:
                    data[key] = json.loads(value)
            else:
                if len(types) > 1:
                    logger().warning(f"Union type with multiple types not supported: {field_type}")
                pydantic_type = real_args[0]
                base_type_conversion(pydantic_type, value)
        else:
            base_type_conversion(field_type, value)
    if data is None:
        return None
    return pydantic_model.model_validate(data)


def pydantic_obj_to_duckdb_data(obj: TypeVar_BaseModel, schema: dict[str, str]) -> list[Any]:
    """Converts a Pydantic object into a list of values suitable for DuckDB table insertion.

    The values in the returned list correspond to the columns defined in the schema, in the same order.

    Args:
        obj (TypeVar_BaseModel): The Pydantic object to convert
        schema (Dict[str, str]): The DuckDB schema mapping field names to their DuckDB types

    Returns:
        List[Any]: List of values in the order matching the schema columns
    """
    obj_dict = obj.model_dump()
    value_record = []

    for column_name, duckdb_type in schema.items():
        value = obj_dict.get(column_name, None)

        if value is None:
            value_record.append(None)
            continue

        # Convert value based on DuckDB type
        if "JSON" in duckdb_type:
            if isinstance(value, list):
                value_record.append(json.dumps(value))
            else:
                value_record.append(json.dumps(value))
        elif "VARCHAR" in duckdb_type:
            value_record.append(str(value))
        elif "INTEGER" in duckdb_type:
            value_record.append(int(value))
        elif "UINT64" in duckdb_type:
            value_record.append(int(value))
        elif "DOUBLE" in duckdb_type:
            value_record.append(float(value))
        elif "BOOLEAN" in duckdb_type:
            value_record.append(bool(value))
        elif "TIMESTAMP" in duckdb_type:
            if isinstance(value, datetime):
                value_record.append(value)
            elif isinstance(value, str):
                value_record.append(time_utils.datetime_from_timestamp_in_ms(value))
            else:
                logger().warning(f"Unknown datetime format for field {column_name}: {value}")
                value_record.append(value)
        else:
            logger().warning(
                f"Unknown DuckDB type {duckdb_type} for field {column_name}, using raw value"
            )
            value_record.append(value)

    return value_record


if __name__ == "__main__":
    # Example Pydantic model
    class ExampleModel(BaseModel):
        name: str = Field(..., json_schema_extra={"primary_key": True})
        age: int
        height: float | None
        email: str | None = Field(None, json_schema_extra={"index": True})
        active: bool
        metadata: dict[str, Any]
        aliases: list[str] | None
        created_at: datetime | None

    # Create a sample instance
    sample_data = {
        "name": "John Doe",
        "age": 30,
        "height": 1.75,
        "email": "john@example.com",
        "active": True,
        "metadata": {"occupation": "engineer", "department": "R&D"},
        "aliases": ["johnd", "jdoe"],
        "created_at": datetime.now(),
    }
    example_obj = ExampleModel.model_validate(sample_data)

    # Test 1: Pydantic to DuckDB Schema conversion
    print("\n1. Testing pydantic_to_db_schema:")
    duckdb_schema = pydantic_to_db_schema(ExampleModel)
    print("DuckDB Schema:")
    for field, type_ in duckdb_schema.items():
        print(f"  {field}: {type_}")

    # Test 2: Pydantic object to DuckDB data conversion
    print("\n2. Testing pydantic_obj_to_duckdb_data:")
    duckdb_values = pydantic_obj_to_duckdb_data(example_obj, duckdb_schema)
    print("DuckDB Values:")
    for field, value in zip(duckdb_schema.keys(), duckdb_values):
        print(f"  {field}: {value} (type: {type(value).__name__})")

    # Test 3: DuckDB data back to Pydantic object
    print("\n3. Testing duckdb_data_to_pydantic_obj:")
    # Simulate DuckDB data (dictionary with string keys)
    duckdb_dict = {field: value for field, value in zip(duckdb_schema.keys(), duckdb_values)}
    reconstructed_obj = duckdb_data_to_pydantic_obj(duckdb_dict, ExampleModel)
    print("Reconstructed Pydantic object:")
    print(reconstructed_obj.model_dump_json(indent=2))

    # Verify round-trip conversion
    print("\n4. Verifying round-trip conversion:")
    print(
        f"Original and reconstructed objects are equal: {example_obj.model_dump() == reconstructed_obj.model_dump()}"
    )

import types as _builtin_types
from datetime import datetime
from types import NoneType
from typing import Any, Union, get_args, get_origin

from pydantic import BaseModel, Field


def pydantic_to_mongodb_schema(pydantic_model: BaseModel) -> dict[str, Any]:
    """
    Converts a Pydantic model into a MongoDB schema representation.

    Args:
    - pydantic_model (BaseModel): The Pydantic model to convert.

    Returns:
    - Dict[str, Any]: MongoDB schema.
    """
    mongo_schema = {"$jsonSchema": {"bsonType": "object", "properties": {}}}

    required_fields = []

    for field_name, field_info in pydantic_model.model_fields.items():
        field_type = field_info.annotation
        field_type_str = str(field_type).lower()
        field_description = field_info.description or ""

        origin = get_origin(field_type)
        args = get_args(field_type)
        bson_type = []

        def base_pydantic_type_to_mongo(origin, field_type) -> list[str]:
            if origin is list:
                bson_type = ["array"]
            elif origin is dict:
                bson_type = ["object"]
            elif "str" in str(field_type).lower():
                bson_type = ["string"]
            elif "int" in str(field_type).lower():
                if "_in_ms" in field_name.lower():
                    bson_type = ["long"]  # hack for timestamp
                else:
                    bson_type = ["int"]
            elif "float" in str(field_type).lower():
                bson_type = ["double"]
            elif "bool" in str(field_type).lower():
                bson_type = ["bool"]
            elif "datetime" in str(field_type).lower():
                bson_type = ["date"]
            else:
                bson_type = ["mixed"]  # Default to mixed
            return bson_type

        _is_union = origin is Union or (
            hasattr(_builtin_types, "UnionType") and origin is _builtin_types.UnionType
        )
        if _is_union:
            # Check if one of the types is NoneType (Optional)
            non_none_args = [arg for arg in args if arg is not NoneType]
            non_none_types = [str(arg).lower() for arg in non_none_args]
            if len(non_none_types) > 1:
                bson_type = ["mixed"]
            else:
                actual_arg = non_none_args[0]
                actual_origin = get_origin(actual_arg)
                if actual_origin is list or "list" in str(actual_arg).lower():
                    bson_type = ["array"]
                elif actual_origin is dict or "dict" in str(actual_arg).lower():
                    bson_type = ["object"]
                else:
                    bson_type = base_pydantic_type_to_mongo(actual_origin, actual_arg)
        else:
            bson_type = base_pydantic_type_to_mongo(origin, field_type)

        _field_origin = get_origin(field_type)
        _is_field_union = _field_origin is Union or (
            hasattr(_builtin_types, "UnionType") and _field_origin is _builtin_types.UnionType
        )
        if _is_field_union and NoneType in get_args(field_type):
            is_optional = True
        else:
            if field_info.is_required():
                is_optional = False
            else:
                is_optional = True

        if is_optional:
            bson_type.append("null")
        else:
            required_fields.append(field_name)

        mongo_schema["$jsonSchema"]["properties"][field_name] = {
            "bsonType": bson_type,
            "description": field_description,
        }

    if required_fields:
        mongo_schema["$jsonSchema"]["required"] = required_fields

    return mongo_schema


def pydantic_to_mongodb_indexes(pydantic_model: BaseModel) -> list[dict[str, Any]]:
    """
    Generates MongoDB index definitions from a Pydantic model.

    Args:
    - pydantic_model (BaseModel): The Pydantic model to analyze.

    Returns:
    - List[Dict[str, Any]]: List of index definitions for MongoDB.
    """
    indexes = []

    for field_name, field_info in pydantic_model.model_fields.items():
        field_metadata = field_info.json_schema_extra or {}

        # Always create an index for primary keys
        if field_metadata.get("primary_key", False):
            indexes.append(
                {
                    "keys": [(field_name, 1)],
                    "name": f"{pydantic_model.__name__.lower()}_{field_name}_pk_idx",
                    "unique": True,
                }
            )

        # Create indexes for other fields if specified
        if field_metadata.get("index", False):
            index_definition = {
                "keys": [(field_name, 1)],
                "name": f"{pydantic_model.__name__.lower()}_{field_name}_idx",
            }

            if field_metadata.get("unique", False):
                index_definition["unique"] = True

            if field_metadata.get("sparse", False):
                index_definition["sparse"] = True

            indexes.append(index_definition)

    return indexes


if __name__ == "__main__":
    # Example Pydantic model
    class ExampleModel(BaseModel):
        name: str = Field(..., json_schema_extra={"primary_key": True})
        age: int
        height: float | None
        email: str | None = Field(None, json_schema_extra={"index": True, "unique": True})
        active: bool
        metadata: dict[str, Any]
        aliases: list[str] | None
        created_at: datetime | None = Field(None, json_schema_extra={"index": True, "sparse": True})

    # Convert to MongoDB schema
    mongodb_schema = pydantic_to_mongodb_schema(ExampleModel)
    print("MongoDB Schema:")
    print(mongodb_schema)

    # Generate MongoDB indexes
    mongodb_indexes = pydantic_to_mongodb_indexes(ExampleModel)
    print("\nMongoDB Indexes:")
    print(mongodb_indexes)

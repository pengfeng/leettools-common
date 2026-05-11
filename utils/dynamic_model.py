import typing
from datetime import datetime
from typing import Any, Optional, Union

from pydantic import BaseModel, Field, create_model

from leettools.common.logging import logger
from leettools.common.utils.obj_utils import TypeVar_BaseModel


def convert_field_type(field_type_str: str, locals_dict: dict[str, type] | None = None) -> type:
    """
    Convert a Python type string to an actual type object robustly.

    Args:
        field_type_str: A string representation of a Python type.
        locals_dict: Optional dictionary of locally defined types/classes to include in eval scope.

    Returns:
        The corresponding Python type object.

    Raises:
        NameError: If the type string contains an unknown type name.
    """
    # Create a dictionary of available types and modules for eval()
    # This helps securely handle types from the `typing` module and built-ins.

    import typing as typing_module

    normalized_field_type = field_type_str.strip().replace("datetime.datetime", "datetime")

    scope = {
        **typing.__dict__,
        "str": str,
        "string": str,
        "int": int,
        "integer": int,
        "number": float,
        "float": float,
        "bool": bool,
        "boolean": bool,
        "dict": dict,
        "object": dict,
        "array": list,
        "list": list,
        "datetime": datetime,
        "typing": typing_module,
        "NoneType": type(None),
    }

    # Add locally defined types if provided
    if locals_dict:
        scope.update(locals_dict)

    # Handle Optional types by stripping "Optional" and "None" for simplicity.
    # The eval() function will interpret 'str | None' or 'typing.Optional[str]' correctly.
    # if "typing.Optional" in field_type_str:
    #     field_type_str = field_type_str.replace("typing.Optional[", "").replace("]", "")
    #     field_type_str = f"{field_type_str} | None"
    # elif "Optional" in field_type_str:
    #     field_type_str = field_type_str.replace("Optional[", "").replace("]", "")
    #     field_type_str = f"{field_type_str} | None"

    try:
        # Evaluate the string as a Python expression to get the type object.
        # The `scope` dictionary ensures that only known and safe types are used.
        return eval(normalized_field_type, {"__builtins__": {}}, scope)
    except NameError as e:
        error_msg = f"Failed to eval type string: {field_type_str}. error: {e}."
        raise NameError(error_msg) from e


def _convert_type(modelType: Any, models: dict[str, type[TypeVar_BaseModel]] = {}) -> type:
    print(f"_convert_type ({type(modelType)}): {modelType}")
    return eval(
        modelType,
        None,
        {
            "array": list,
            "number": float,
            "integer": int,
            "string": str,
            "List": list,
            "Dict": dict,
            "Timestamp": datetime,
            "Any": Any,
            **models,
        },
    )


def _is_schema_dump(schema_dict: dict[str, Any]) -> bool:
    """Check if the given dict is a schema dump from model_json_schema()."""
    return (
        isinstance(schema_dict, dict)
        and "properties" in schema_dict
        and "title" in schema_dict
        and "type" in schema_dict
    )


def create_pydantic_model(
    model_name: str,
    schema_dict: dict[str, Any],
    models: dict[str, type[TypeVar_BaseModel]] = {},
) -> type[BaseModel]:
    """
    Create a dynamic pydantic model from a schema dict.

    Args:
    - model_name: The name of the model.
    - schema_dict: The schema dict, in the format of {"field_name": "field_type"}.
    - models: The models to be used in the schema dict.

    Returns:
    - The new model.
    """
    logger().info(
        f"Creating dynamic model '{model_name}' from schema: {schema_dict} with models: {list(models.keys())}"
    )

    if _is_schema_dump(schema_dict):
        return create_pydantic_model_from_schema_dump(schema_dict)

    fields = {
        field_name: (Optional[_convert_type(field_type, models)], None)
        for field_name, field_type in schema_dict.items()
    }
    model = create_model(model_name, **fields)
    return model


def gen_pydantic_example(model_cls: type[TypeVar_BaseModel], show_type: bool) -> dict[str, Any]:
    """
    Generates example JSON data from a Pydantic model.
    Handles all field types including nested models, lists, dictionaries, and optionals.

    Args:
    - model_cls: The Pydantic model class.
    - show_type: Show the type in the example, use example value if False.

    Returns:
    - Dict[str, Any]: Example JSON data
    """
    example = {}

    for field_name, field_info in model_cls.model_fields.items():
        field_type = field_info.annotation

        example[field_name] = _get_example_value(field_type, show_type)

    return example


def _get_example_value(field_type: Any, show_type: bool) -> Any:
    """
    Returns an example value based on the field type.
    Recursively handles nested models, lists, and dictionaries.
    """
    if hasattr(field_type, "__origin__"):  # Handles generics (List, Dict, Optional, Union)
        if field_type.__origin__ is list and field_type.__args__:
            return [
                _get_example_value(field_type.__args__[0], show_type)
            ]  # Example list with one item
        elif field_type.__origin__ is dict and len(field_type.__args__) == 2:
            return {"key": _get_example_value(field_type.__args__[1], show_type)}  # Example dict
        elif field_type.__origin__ is Union and type(None) in field_type.__args__:
            return _get_example_value(field_type.__args__[0], show_type)  # Handle Optional[X] as X

    elif _issubclass_safe(field_type, BaseModel):  # Handles nested Pydantic models
        return gen_pydantic_example(field_type, show_type)

    # Default example values based on primitive types
    if show_type:
        example_values = {
            int: "int",
            float: "float",
            str: "str",
            bool: "bool",
            datetime: "datetime",
        }
    else:
        example_values = {
            int: 42,
            float: 3.14,
            str: "example",
            bool: True,
            datetime: "2025-01-01T00:00:00Z",
        }

    return example_values.get(field_type, None)  # Default to None for unsupported types


def _issubclass_safe(cls, base):
    """Safe issubclass check to avoid errors with non-class types"""
    try:
        return issubclass(cls, base)
    except TypeError:
        return False


def create_pydantic_model_from_schema_dump(
    schema_dump: dict[str, Any],
) -> type[BaseModel]:
    """Creates a Pydantic model from a schema dump generated by model_json_schema().

    Args:
        schema_dump: A dictionary containing the schema dump from model_json_schema().
            Expected to have 'properties', 'required', 'title', and 'type' fields.

    Returns:
        Type[TypeVar_BaseModel]: A new Pydantic model class based on the schema.

    Example:
        >>> schema = model.model_json_schema()
        >>> DynamicModel = create_pydantic_model_from_schema_dump(schema)
        >>> instance = DynamicModel(field1="value1")
    """
    if not isinstance(schema_dump, dict):
        raise ValueError(f"Schema dump must be a dictionary but got: {schema_dump}")

    missing_keys = []
    for key in ["properties", "title", "type"]:
        if key not in schema_dump:
            missing_keys.append(key)
    if missing_keys:
        raise ValueError(f"Schema dump missing required keys: {missing_keys}. Got: {schema_dump}")

    schema_field_keys = {
        "title",
        "type",
        "description",
        "default",
        "anyOf",
        "format",
        "items",
        "properties",
        "additionalProperties",
        "enum",
        "const",
        "oneOf",
        "allOf",
        "required",
        "examples",
        "deprecated",
        "readOnly",
        "writeOnly",
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "minItems",
        "maxItems",
        "uniqueItems",
        "minLength",
        "maxLength",
        "pattern",
    }

    def _extract_field_kwargs(field_schema: dict[str, Any]) -> dict[str, Any]:
        json_schema_extra = {
            key: value for key, value in field_schema.items() if key not in schema_field_keys
        }
        field_kwargs: dict[str, Any] = {}
        if field_schema.get("description") is not None:
            field_kwargs["description"] = field_schema["description"]
        if field_schema.get("title") is not None:
            field_kwargs["title"] = field_schema["title"]
        if json_schema_extra:
            field_kwargs["json_schema_extra"] = json_schema_extra
        return field_kwargs

    fields = {}
    required_fields = schema_dump.get("required", [])

    for field_name, field_schema in schema_dump["properties"].items():
        field_kwargs = _extract_field_kwargs(field_schema)
        # Handle anyOf fields (typically used for optional fields)
        if "anyOf" in field_schema:
            types = []
            for type_info in field_schema["anyOf"]:
                # Skip entries without 'type' key (malformed schema)
                if "type" not in type_info:
                    continue
                if type_info["type"] == "null":
                    continue
                types.append(_convert_schema_type_with_format(type_info))

            # Handle case where all entries were malformed/filtered out
            if not types:
                # Default to Any for malformed fields
                field_type = Optional[Any] if field_name not in required_fields else Any
            else:
                # If field is not required, make it Optional
                if field_name not in required_fields:
                    field_type = Optional[types[0] if len(types) == 1 else tuple(types)]
                else:
                    field_type = types[0] if len(types) == 1 else Union[tuple(types)]

        else:
            # Handle direct type fields
            field_type = _convert_schema_type_with_format(field_schema)
            if field_name not in required_fields:
                field_type = Optional[field_type]

        # Handle default values and field creation
        if field_name in required_fields:
            fields[field_name] = (field_type, Field(..., **field_kwargs))
        else:
            # For object and array types, use default_factory
            # Check anyOf first, then fallback to direct type
            field_type_str = None
            if "anyOf" in field_schema:
                for type_info in field_schema["anyOf"]:
                    # Skip entries without 'type' key (malformed schema)
                    if "type" not in type_info:
                        continue
                    if type_info["type"] != "null":
                        field_type_str = type_info["type"]
                        break
            else:
                field_type_str = field_schema.get("type")

            # Handle case where field_type_str is None (all entries were malformed)
            if field_type_str is None:
                field_type_str = "string"  # Default to string for unknown types

            if field_type_str == "object":
                fields[field_name] = (field_type, Field(default_factory=dict, **field_kwargs))
            elif field_type_str == "array":
                fields[field_name] = (field_type, Field(default_factory=list, **field_kwargs))
            else:
                default = field_schema.get("default", None)
                fields[field_name] = (field_type, Field(default=default, **field_kwargs))

    model_name = schema_dump.get("title", "DynamicModel")

    # Create the model using create_model with BaseModel
    model = create_model(model_name, __base__=BaseModel, **fields)

    logger().info(
        f"Created dynamic model from schema dump: '{model_name}', fields: {list(fields.keys())}"
    )

    return model


def _convert_schema_type_with_format(type_schema: dict[str, Any]) -> type:
    """Converts a JSON schema type definition to a Python type, considering format hints.

    Args:
        type_schema: The type schema dictionary from the JSON schema.

    Returns:
        Type: The corresponding Python type.
    """
    type_str = type_schema.get("type")
    format_str = type_schema.get("format")

    # Handle date-time format for string type
    if type_str == "string" and format_str == "date-time":
        return datetime

    if type_str is None:
        # sometimes the schema dump may miss the 'type' key
        logger().warning(f"Type schema missing 'type': {type_schema}")
        type_str = "object"  # Default to object if type is missing

    return convert_field_type(type_str)

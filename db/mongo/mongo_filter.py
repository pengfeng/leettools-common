from typing import Any

from leettools.common.db.filter import BaseCondition, Filter


def to_mongo_filter(filter: Filter | BaseCondition) -> dict[str, Any]:
    if isinstance(filter, BaseCondition):
        return condition_to_mongo(filter)

    if filter.relation is None:
        # Single condition with no logical relation
        condition = filter.conditions[0]
        if isinstance(condition, BaseCondition):
            return condition_to_mongo(condition)
        elif isinstance(condition, Filter):
            return to_mongo_filter(condition)

    mongo_relation_map = {"and": "$and", "or": "$or", "not": "$not"}

    relation = mongo_relation_map[filter.relation]
    conditions = []

    for condition in filter.conditions:
        if isinstance(condition, BaseCondition):
            conditions.append(condition_to_mongo(condition))
        elif isinstance(condition, Filter):
            conditions.append(to_mongo_filter(condition))

    # For 'not', it must only wrap one condition
    if filter.relation == "not":
        return {relation: conditions[0]}

    return {relation: conditions}


def condition_to_mongo(condition: BaseCondition) -> dict[str, Any]:
    operator_map = {
        "==": "$eq",
        "!=": "$ne",
        ">": "$gt",
        "<": "$lt",
        ">=": "$gte",
        "<=": "$lte",
        "in": "$in",
        "like": "$regex",
    }

    operator = condition.operator
    field = condition.field
    value = condition.value

    if operator == "like":
        return {field: {operator_map[operator]: value, "$options": "i"}}  # Case-insensitive regex
    return {field: {operator_map[operator]: value}}


if __name__ == "__main__":
    # Example usage:
    example_filter = Filter(
        relation="and",
        conditions=[
            BaseCondition(field="age", operator=">", value=30),
            Filter(
                relation="or",
                conditions=[
                    BaseCondition(field="name", operator="like", value="John"),
                    BaseCondition(field="status", operator="==", value="active"),
                ],
            ),
        ],
    )

    mongo_query = to_mongo_filter(example_filter)
    print(mongo_query)

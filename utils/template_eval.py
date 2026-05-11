import re
from typing import Any

from jinja2 import (
    BaseLoader,
    Environment,
    TemplateSyntaxError,
    Undefined,
    UndefinedError,
    meta,
)

from leettools.common import exceptions
from leettools.common.logging import logger


class KeepPlaceholderUndefined(Undefined):
    def __str__(self):
        return f"{{{{ {self._undefined_name} }}}}"


def render_template(
    template_str: str, variables: dict[str, Any], allow_partial: bool | None = False
) -> str:
    """
    Render a Jinja2 template string with the given variables. If allow_partial is True,
    the template will be rendered even if some variables are missing. The missing variables
    will be replaced with placeholders. If allow_partial is False, an exception will be
    raised if any variables are missing.

    Args:
    - template_str: The Jinja2 template string.
    - variables: The variables to render the template with.
    - allow_partial: Whether to allow partial rendering. Defaults to False.

    Returns:
    - The rendered template string.
    """
    if "{{{{" in template_str:
        template_str = template_str.format(**variables)

    try:
        # Create an environment with a BaseLoader to prevent autoescaping,
        # which is useful for non-HTML templates
        if allow_partial:
            env = Environment(
                loader=BaseLoader(),
                autoescape=False,
                undefined=KeepPlaceholderUndefined,
            )
        else:
            env = Environment(loader=BaseLoader(), autoescape=False)
        template = env.from_string(template_str)
        return template.render(variables)
    except UndefinedError as e:
        logger().error(f"template_str: {template_str}")
        logger().error(f"variables: {variables}")
        raise exceptions.MissingParametersException(f"Error: Undefined variable. {e}")
    except TemplateSyntaxError as e:
        logger().error(f"template_str: {template_str}")
        logger().error(f"variables: {variables}")
        raise exceptions.UnexpectedCaseException(f"Error: Malformed template. {e}")
    except Exception as e:
        logger().error(f"template_str: {template_str}")
        logger().error(f"variables: {variables}")
        # Catch-all for any other Jinja2-related errors or general exceptions
        raise exceptions.UnexpectedCaseException(f"Unexpected error: {e}")


def find_template_variables(template_str: str) -> set[str]:
    """
    Find all variables in the template string that are not local variables.

    Args:
        template_str: The template string to search.

    Returns:
        A set of variable names found in the template.
    """
    if "{{{{" in template_str:
        local_vars = find_local_variables(template_str)
        var_dict = {}
        for local_var in local_vars:
            var_dict[local_var] = "test_placeholder"
        template_str = template_str.format(**var_dict)

    env = Environment()
    ast = env.parse(template_str)
    # meta.find_undeclared_variables returns a set of all undeclared variables found in the AST
    undeclared_variables = meta.find_undeclared_variables(ast)
    return undeclared_variables


def find_local_variables(template_str: str) -> set[str]:
    """
    Find all local variables in the template string as specified by {variable_name}.

    Local variables are defined as single curly-brace placeholders, e.g., {variable_name},
    but not double curly-brace Jinja2 variables (e.g., {{ variable_name }}).

    Args:
        template_str: The template string to search.

    Returns:
        A set of local variable names found in the template.
    """
    # Regex to match {variable_name} but not {{ variable_name }}
    # Negative lookbehind for '{' and negative lookahead for '}'
    pattern = r"(?<!{){([a-zA-Z_][a-zA-Z0-9_]*)}(?!})"
    matches = re.findall(pattern, template_str)
    return set(matches)


# Example usage
if __name__ == "__main__":
    template_str = """
    {% block header %}
    Hello {{ name }}!
    {% endblock %}

    {% block list %}
    {% for item in items %}
    - {{ item }}
    {% endfor %}
    {% endblock %}

    Undefined: {{ undefined_variable }}
    """
    variables = {"name": "John Doe", "items": ["Apple", "Banana", "Cherry"]}

    result = render_template(template_str, variables)
    print(result)
    print("===========================")

    result = render_template(template_str, variables, allow_partial=True)
    print(result)
    print("===========================")

    variables["undefined_variable"] = "This variable is now defined"
    result = render_template(template_str, variables)
    print(result)
    print("===========================")

    template_variables = find_template_variables(template_str)
    print(template_variables)

    local_variables = find_local_variables(template_str)
    print(local_variables)

    # template that needs to be variable replacement first

    print("==========Double quotes=================")

    template_str_double = """
    {{% block header %}}
    Hello {{{{ name }}}}!
    {{% endblock %}}

    {{% block list %}}
    {{% for item in items %}}
    - {{{{ item }}}}
    {{% endfor %}}
    {{% endblock %}}

    Undefined: {{{{ undefined_variable }}}}

    local_var: {local_var}
    """
    local_vars = find_local_variables(template_str_double)
    print("==========Local variables=================")
    print(local_vars)

    template_variables_double = find_template_variables(template_str_double)
    print("==========Template variables=================")
    print(template_variables_double)

    print("==========Template variables after format=================")
    x = template_str_double.format(local_var="test")
    print(x)
    template_variables_double = find_template_variables(x)
    print(template_variables_double)

    print("==========String interpolation=================")

    y = f"{template_str_double}"
    print(y)

    print("==========Local variables=================")
    local_vars = find_local_variables(y)
    print(local_vars)
    var_dict = {}
    for local_var in local_vars:
        var_dict[local_var] = "test_placeholder"

    print("==========Template variables=================")
    y = y.format(**var_dict)
    print(y)
    template_variables_double = find_template_variables(y)
    print(template_variables_double)

    print("==========Format with empty var list=================")
    test_template = """
    Undefined: {{{{ undefined_variable }}}}
    """
    test_template_formatted = test_template.format({"x": "1231"})
    print(test_template_formatted)
    template_variables_double = find_template_variables(test_template)
    print(template_variables_double)

    test_template = """
    Undefined: {{{{ undefined_variable }}}}
    local_var: {local_var}
    """
    try:
        test_template_formatted = test_template.format()
    except Exception:
        print("Formatting a string containing local var with an empty var list will raise an error")

    test_template_formatted = test_template.format(local_var="test_9999")
    print(test_template_formatted)

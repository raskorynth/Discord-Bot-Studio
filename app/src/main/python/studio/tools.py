"""Editor helpers called from Kotlin."""
import json


def check(code, filename="file.py"):
    """Returns '' or a JSON description of the first syntax error."""
    try:
        compile(code, filename, "exec", dont_inherit=True)
    except SyntaxError as error:
        return json.dumps({"line": error.lineno or 1, "col": error.offset or 1, "message": error.msg})
    except ValueError as error:
        return json.dumps({"line": 1, "col": 1, "message": str(error)})
    return ""

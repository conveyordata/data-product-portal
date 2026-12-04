import ast
from collections.abc import Callable
from pathlib import Path

import app

APP_DIR = Path(app.__file__).parent


def _is_422(node: ast.expr) -> bool:
    return isinstance(node, ast.Attribute) and node.attr.startswith("HTTP_422")


def _is_validation_errors(node: ast.expr | None) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "errors"
    )


def _is_raw_status(node: ast.expr) -> bool:
    if isinstance(node, ast.Tuple):
        return any(_is_raw_status(element) for element in node.elts)
    return (
        isinstance(node, ast.Constant)
        and type(node.value) is int
        and 100 <= node.value <= 599
    )


def _is_status_target(node: ast.expr) -> bool:
    if isinstance(node, ast.Subscript):
        return isinstance(node.slice, ast.Constant) and node.slice.value == "status"
    if isinstance(node, ast.Attribute):
        return node.attr == "status_code"
    return isinstance(node, ast.Name) and node.id == "status_code"


def _http_exception(node: ast.AST) -> ast.Call | None:
    if isinstance(node, ast.Call) and ast.unparse(node.func).endswith("HTTPException"):
        return node
    return None


def _argument(call: ast.Call, name: str, position: int) -> ast.expr | None:
    for keyword in call.keywords:
        if keyword.arg == name:
            return keyword.value
    return call.args[position] if len(call.args) > position else None


def _invalid_422_raises(tree: ast.AST) -> list[int]:
    lines = []
    for node in ast.walk(tree):
        call = _http_exception(node)
        if call is None:
            continue
        status_code = _argument(call, "status_code", 0)
        if (
            status_code is not None
            and _is_422(status_code)
            and not _is_validation_errors(_argument(call, "detail", 1))
        ):
            lines.append(call.lineno)
    return sorted(lines)


def _raw_status_codes(tree: ast.AST) -> list[int]:
    lines = []
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword):
            flagged = node.arg == "status_code" and _is_raw_status(node.value)
        elif isinstance(node, ast.Call):
            flagged = (
                _http_exception(node) is not None
                and bool(node.args)
                and _is_raw_status(node.args[0])
            )
        elif isinstance(node, ast.Assign):
            flagged = _is_raw_status(node.value) and any(
                _is_status_target(target) for target in node.targets
            )
        elif isinstance(node, ast.Compare):
            flagged = _is_status_target(node.left) and any(
                _is_raw_status(comparator) for comparator in node.comparators
            )
        else:
            continue
        if flagged:
            lines.append(node.lineno)
    return sorted(lines)


def _offenders(check: Callable[[ast.AST], list[int]]) -> list[str]:
    return [
        f"{path.relative_to(APP_DIR.parent)}:{line}"
        for path in APP_DIR.rglob("*.py")
        for line in check(ast.parse(path.read_text()))
    ]


def test_invalid_422_raises__flags_details_other_than_validation_errors():
    tree = ast.parse(
        'HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="no")\n'
        "HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, message)\n"
        "HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)\n"
        "HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=exc.errors())\n"
        'HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="fine")\n'
    )
    assert _invalid_422_raises(tree) == [1, 2, 3]


def test_raw_status_codes__flags_integers():
    tree = ast.parse(
        "HTTPException(status_code=404)\n"
        "HTTPException(400)\n"
        "status_code = 500\n"
        'error["status"] = 422\n'
        "response.status_code in (401, 403)\n"
        "status_code >= 400\n"
        "HTTPException(status_code=status.HTTP_404_NOT_FOUND)\n"
        "response.status_code != status.HTTP_200_OK\n"
        "timeout = 300\n"
    )
    assert _raw_status_codes(tree) == [1, 2, 3, 4, 5, 6]


def test_app__raises_422_only_with_validation_errors():
    assert _offenders(_invalid_422_raises) == [], (
        "Clients parse a 422 as HTTPValidationError: use 400 or 409"
    )


def test_app__uses_status_constants():
    assert _offenders(_raw_status_codes) == [], "Use fastapi.status constants"

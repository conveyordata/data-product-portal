import ast
from collections.abc import Callable
from pathlib import Path

import app

APP_DIR = Path(app.__file__).parent


def _is_422(node: ast.expr) -> bool:
    if isinstance(node, ast.Attribute):
        return node.attr.startswith("HTTP_422")
    return isinstance(node, ast.Constant) and node.value == 422


def _is_text(node: ast.expr) -> bool:
    if isinstance(node, ast.Constant):
        return isinstance(node.value, str)
    if isinstance(node, ast.Call):
        return isinstance(node.func, ast.Name) and node.func.id == "str"
    return isinstance(node, ast.JoinedStr)


def _is_raw_status(node: ast.expr) -> bool:
    if isinstance(node, ast.Tuple):
        return any(_is_raw_status(element) for element in node.elts)
    return (
        isinstance(node, ast.Constant)
        and type(node.value) is int
        and 100 <= node.value <= 599
    )


def _is_status_target(node: ast.expr) -> bool:
    return ast.unparse(node).endswith(("status_code", "['status']"))


def _text_422_raises(tree: ast.AST) -> list[int]:
    lines = []
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and ast.unparse(node.func).endswith("HTTPException")
        ):
            continue
        kwargs = {kw.arg: kw.value for kw in node.keywords}
        status_code = kwargs.get("status_code", node.args[0] if node.args else None)
        detail = kwargs.get("detail", node.args[1] if len(node.args) > 1 else None)
        if (
            status_code is not None
            and detail is not None
            and _is_422(status_code)
            and _is_text(detail)
        ):
            lines.append(node.lineno)
    return lines


def _raw_status_codes(tree: ast.AST) -> list[int]:
    lines = []
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword):
            raw = node.arg == "status_code" and _is_raw_status(node.value)
        elif isinstance(node, ast.Call):
            raw = (
                ast.unparse(node.func).endswith("HTTPException")
                and bool(node.args)
                and _is_raw_status(node.args[0])
            )
        elif isinstance(node, ast.Assign):
            raw = _is_raw_status(node.value) and any(
                _is_status_target(target) for target in node.targets
            )
        elif isinstance(node, ast.Compare):
            raw = _is_status_target(node.left) and any(
                _is_raw_status(comparator) for comparator in node.comparators
            )
        else:
            continue
        if raw:
            lines.append(node.lineno)
    return sorted(lines)


def _offenders(check: Callable[[ast.AST], list[int]]) -> list[str]:
    return [
        f"{path.relative_to(APP_DIR.parent)}:{line}"
        for path in APP_DIR.rglob("*.py")
        for line in check(ast.parse(path.read_text()))
    ]


def test_text_422_raises__flags_text_details():
    tree = ast.parse(
        'HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="no")\n'
        "HTTPException(422, str(e))\n"
        "HTTPException(status_code=422, detail=exc.errors())\n"
        'HTTPException(status_code=400, detail="fine")\n'
    )
    assert _text_422_raises(tree) == [1, 2]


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


def test_app__has_no_422_with_text_detail():
    assert _offenders(_text_422_raises) == [], (
        "Clients parse a 422 as HTTPValidationError: use 400 or 409"
    )


def test_app__uses_status_constants():
    assert _offenders(_raw_status_codes) == [], "Use fastapi.status constants"

import ast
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


def test_text_422_raises__flags_text_details():
    tree = ast.parse(
        'HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="no")\n'
        "HTTPException(422, str(e))\n"
        "HTTPException(status_code=422, detail=exc.errors())\n"
        'HTTPException(status_code=400, detail="fine")\n'
    )
    assert _text_422_raises(tree) == [1, 2]


def test_app__has_no_422_with_text_detail():
    offenders = [
        f"{path.relative_to(APP_DIR.parent)}:{line}"
        for path in APP_DIR.rglob("*.py")
        for line in _text_422_raises(ast.parse(path.read_text()))
    ]
    assert offenders == [], "Clients parse a 422 as HTTPValidationError: use 400 or 409"

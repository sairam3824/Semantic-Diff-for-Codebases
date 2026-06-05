from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
from typing import Any

from semdiff.models import CodeUnit, UnitKind


@dataclass(frozen=True, slots=True)
class LanguageSpec:
    alias: str
    parser_name: str
    extensions: tuple[str, ...]


SUPPORTED_LANGUAGES: dict[str, LanguageSpec] = {
    "py": LanguageSpec("py", "python", (".py",)),
    "js": LanguageSpec("js", "javascript", (".js", ".jsx")),
    "ts": LanguageSpec("ts", "typescript", (".ts", ".tsx")),
    "go": LanguageSpec("go", "go", (".go",)),
}


class TreeSitterUnavailable(RuntimeError):
    """Raised when no supported tree-sitter backend is installed."""


def _load_parser_from_backend(language_name: str) -> Any:
    raw_backends = {
        "python": ("tree_sitter_python", "language"),
        "javascript": ("tree_sitter_javascript", "language"),
        "go": ("tree_sitter_go", "language"),
    }
    if language_name == "typescript":
        raw_backends["typescript"] = ("tree_sitter_typescript", "language_typescript")

    raw_backend = raw_backends.get(language_name)
    if raw_backend is not None:
        try:
            from tree_sitter import Language, Parser

            module_name, attribute_name = raw_backend
            module = import_module(module_name)
            language = Language(getattr(module, attribute_name)())
            return Parser(language)
        except ModuleNotFoundError:
            pass

    errors: list[str] = []
    for module_name in ("tree_sitter_language_pack", "tree_sitter_languages"):
        try:
            module = import_module(module_name)
        except ModuleNotFoundError:
            continue
        if hasattr(module, "get_parser"):
            try:
                return module.get_parser(language_name)
            except Exception as exc:  # pragma: no cover - defensive fallback
                errors.append(f"{module_name}: {exc}")
                continue
        errors.append(f"{module_name} missing get_parser()")
    if errors:
        raise TreeSitterUnavailable("; ".join(errors))
    raise TreeSitterUnavailable(
        "Install tree-sitter with language grammars, tree-sitter-language-pack, or tree_sitter_languages to parse code."
    )


def extract_units(language: str, file_path: str, source: str) -> list[CodeUnit]:
    spec = SUPPORTED_LANGUAGES.get(language)
    if spec is None:
        return []
    parser = _load_parser_from_backend(spec.parser_name)
    tree = parser.parse(source.encode("utf-8"))
    if language == "py":
        return _extract_python_units(tree.root_node, source, file_path, language)
    if language in {"js", "ts"}:
        return _extract_js_like_units(tree.root_node, source, file_path, language)
    if language == "go":
        return _extract_go_units(tree.root_node, source, file_path, language)
    return []


def _slice_source(source: str, node: Any) -> str:
    return source[node.start_byte : node.end_byte]


def _node_text(source: str, node: Any | None) -> str:
    if node is None:
        return ""
    return _slice_source(source, node)


def _qualified_name(namespace: list[str], name: str) -> str:
    if not namespace:
        return name
    return ".".join([*namespace, name])


def _extract_python_units(root: Any, source: str, file_path: str, language: str) -> list[CodeUnit]:
    units: list[CodeUnit] = []

    def visit(node: Any, namespace: list[str]) -> None:
        if node.type == "decorated_definition":
            inner = node.child_by_field_name("definition")
            if inner is None and node.named_children:
                inner = node.named_children[-1]
            if inner is not None:
                visit(inner, namespace)
            return

        next_namespace = namespace
        if node.type == "class_definition":
            name_node = node.child_by_field_name("name")
            name = _node_text(source, name_node)
            qualname = _qualified_name(namespace, name)
            units.append(
                CodeUnit(
                    kind=UnitKind.CLASS,
                    language=language,
                    file_path=file_path,
                    name=name,
                    qualified_name=qualname,
                    source=_slice_source(source, node),
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                )
            )
            next_namespace = [*namespace, name]
        elif node.type == "function_definition":
            name_node = node.child_by_field_name("name")
            name = _node_text(source, name_node)
            qualname = _qualified_name(namespace, name)
            units.append(
                CodeUnit(
                    kind=UnitKind.FUNCTION,
                    language=language,
                    file_path=file_path,
                    name=name,
                    qualified_name=qualname,
                    source=_slice_source(source, node),
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                )
            )
            next_namespace = [*namespace, name]

        for child in getattr(node, "named_children", []):
            visit(child, next_namespace)

    visit(root, [])
    return units


def _extract_js_like_units(root: Any, source: str, file_path: str, language: str) -> list[CodeUnit]:
    units: list[CodeUnit] = []

    def capture(kind: UnitKind, node: Any, namespace: list[str], name: str) -> list[str]:
        qualname = _qualified_name(namespace, name)
        units.append(
            CodeUnit(
                kind=kind,
                language=language,
                file_path=file_path,
                name=name,
                qualified_name=qualname,
                source=_slice_source(source, node),
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
            )
        )
        return [*namespace, name]

    def inferred_name(node: Any) -> str:
        name_node = node.child_by_field_name("name")
        if name_node is not None:
            return _node_text(source, name_node)
        if node.named_children:
            return _node_text(source, node.named_children[0])
        return "anonymous"

    def visit(node: Any, namespace: list[str]) -> None:
        next_namespace = namespace
        if node.type == "class_declaration":
            name = inferred_name(node)
            next_namespace = capture(UnitKind.CLASS, node, namespace, name)
        elif node.type in {"function_declaration", "generator_function_declaration"}:
            name = inferred_name(node)
            next_namespace = capture(UnitKind.FUNCTION, node, namespace, name)
        elif node.type == "method_definition":
            name = inferred_name(node)
            next_namespace = capture(UnitKind.FUNCTION, node, namespace, name)
        elif node.type == "variable_declarator":
            name_node = node.child_by_field_name("name")
            value_node = node.child_by_field_name("value")
            name = _node_text(source, name_node)
            if value_node is not None and value_node.type in {
                "arrow_function",
                "function_expression",
                "generator_function",
            }:
                next_namespace = capture(UnitKind.FUNCTION, node, namespace, name)
            elif value_node is not None and value_node.type == "class":
                next_namespace = capture(UnitKind.CLASS, node, namespace, name)

        for child in getattr(node, "named_children", []):
            visit(child, next_namespace)

    visit(root, [])
    return units


def _extract_go_units(root: Any, source: str, file_path: str, language: str) -> list[CodeUnit]:
    units: list[CodeUnit] = []

    def capture(kind: UnitKind, node: Any, namespace: list[str], name: str) -> list[str]:
        qualname = _qualified_name(namespace, name)
        units.append(
            CodeUnit(
                kind=kind,
                language=language,
                file_path=file_path,
                name=name,
                qualified_name=qualname,
                source=_slice_source(source, node),
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
            )
        )
        return [*namespace, name]

    def visit(node: Any, namespace: list[str]) -> None:
        next_namespace = namespace
        if node.type == "function_declaration":
            name = _node_text(source, node.child_by_field_name("name"))
            next_namespace = capture(UnitKind.FUNCTION, node, namespace, name)
        elif node.type == "method_declaration":
            name = _node_text(source, node.child_by_field_name("name"))
            next_namespace = capture(UnitKind.FUNCTION, node, namespace, name)
        elif node.type == "type_spec":
            name = _node_text(source, node.child_by_field_name("name"))
            type_node = node.child_by_field_name("type")
            if type_node is not None and type_node.type in {"struct_type", "interface_type"}:
                next_namespace = capture(UnitKind.CLASS, node, namespace, name)

        for child in getattr(node, "named_children", []):
            visit(child, next_namespace)

    visit(root, [])
    return units

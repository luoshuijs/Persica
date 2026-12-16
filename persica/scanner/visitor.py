import ast
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from _ast import expr

    from persica.scanner.graph import ClassGraph


class ClassMetadata(NamedTuple):
    name: str
    parents: tuple[str, ...]


class ClassVisitor(ast.NodeVisitor):
    def __init__(self, graph: "ClassGraph", module_prefix: str, is_package: bool = False):
        self.graph = graph
        self.classes: list[ClassMetadata] = []
        self.imports: dict[str, str] = {}  # 映射本地名称到完整的模块路径
        self.module_prefix = module_prefix  # 当前模块的完整路径
        self.is_package = is_package

    def visit_ImportFrom(self, node):
        """
        处理形如 `from module import ClassName` 的导入语句。
        """
        module = self._resolve_import_from_module(node)
        for alias in node.names:
            if alias.name == "*":
                # 对于 'from module import *'，可以根据实际需求处理
                pass
            else:
                local_name = alias.asname or alias.name
                full_name = f"{module}.{alias.name}"
                self.imports[local_name] = full_name

    def _resolve_import_from_module(self, node: ast.ImportFrom) -> str:
        module = node.module or ""
        if node.level == 0:
            return module

        package_parts = self.module_prefix.split(".") if self.is_package else self.module_prefix.split(".")[:-1]
        upward_levels = max(node.level - 1, 0)
        if upward_levels:
            package_parts = package_parts[:-upward_levels]

        if module:
            package_parts.extend(module.split("."))
        return ".".join(package_parts)

    def visit_Import(self, node):
        """
        处理形如 `import module` 或 `import module as mod` 的导入语句。
        """
        for alias in node.names:
            local_name = alias.asname or alias.name
            self.imports[local_name] = alias.name  # 直接存储模块的完整路径

    def visit_FunctionDef(self, _node: ast.FunctionDef) -> None:
        pass

    def visit_AsyncFunctionDef(self, _node: ast.AsyncFunctionDef) -> None:
        pass

    def visit_ClassDef(self, node):
        """
        处理类定义，提取类名、父类，并添加到 ClassGraph 中。
        """
        class_name = f"{self.module_prefix}.{node.name}"
        parent_names = set()
        for base in node.bases:
            parent_full_name = self.resolve_full_name(base)
            if parent_full_name:
                parent_names.add(parent_full_name)
        self.classes.append(ClassMetadata(class_name, tuple(parent_names)))
        self.graph.add_class(class_name, parent_names, self.module_prefix)

    def resolve_full_name(self, node: "expr") -> str | None:
        """
        解析父类的完整模块路径和类名。
        """
        if isinstance(node, ast.Name):
            # 直接使用的类名，检查是否为导入的别名
            name = node.id
            return self.imports.get(name, f"{self.module_prefix}.{name}")
        if isinstance(node, ast.Attribute):
            # 处理形如 module.ClassName 的父类
            names = []
            while isinstance(node, ast.Attribute):
                names.insert(0, node.attr)
                node = node.value
            if isinstance(node, ast.Name):
                names.insert(0, node.id)
                base_name = names[0]
                full_name = ".".join(names)
                # 检查是否在导入的模块中
                if base_name in self.imports:
                    imported_base = self.imports[base_name]
                    full_name = ".".join([imported_base] + names[1:])
                return full_name
            if isinstance(node, ast.Call):
                # 处理泛型类型，例如 `List[int]`
                return self.resolve_full_name(node.func)
        elif isinstance(node, ast.Subscript):
            # 处理带有下标的类型，例如 `List[int]`
            return self.resolve_full_name(node.value)
        return None  # 其他情况返回 None

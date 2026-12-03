"""Impact analysis by reading the code, not by asking a model.

The index parses each source file for the elements it reads (a literal path, a constant from Paths, or a prefix with a
field chosen at runtime) and for the shared libraries it imports. A module is impacted by an element if it reads it,
or imports a library that does. A runtime-built path cannot be resolved, so every element under its prefix is a
'possible' impact: included in the plan, and flagged for a short review."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass

_CLASS = re.compile(r"public final class (\w+)")
_IMPORT = re.compile(r"import com\.getnet\.platforms\.common\.(\w+)\.(\w+);")
_DEF = re.compile(r"(?:public|private) static final String (\w+) = \"([^\"]+)\";")
_READ = re.compile(r"m\.read\(([^;]*)\);")


@dataclass(frozen=True)
class Impact:
    certain: frozenset[str]
    possible: frozenset[str]

    @property
    def all(self) -> frozenset[str]:
        return self.certain | self.possible


class CodeIndex:
    def __init__(self, files: dict[str, str], elements: list[str]) -> None:
        self.elements = sorted(elements)
        consts: dict[str, str] = {}
        for text in files.values():
            for name, value in _DEF.findall(text):
                if "public" in text and f"public static final String {name}" in text:
                    consts[f"Paths.{name}"] = value
        self.reads: dict[str, set[str]] = defaultdict(set)
        self.prefixes: dict[str, set[str]] = defaultdict(set)
        self.imports: dict[str, set[str]] = defaultdict(set)
        class_to_module: dict[str, str] = {}
        raw_imports: dict[str, list[str]] = {}
        for path, text in files.items():
            parts = path.split("/")
            if len(parts) < 2 or parts[1] == "paths":
                continue
            module = parts[1]
            m = _CLASS.search(text)
            if m:
                class_to_module[m.group(1)] = module
            local = {n: v for n, v in _DEF.findall(text)}
            raw_imports[module] = [cls for _pkg, cls in _IMPORT.findall(text) if cls != "Paths"]
            for arg in _READ.findall(text):
                arg = arg.strip()
                if arg.startswith('"') and arg.endswith('"'):
                    self.reads[module].add(arg.strip('"'))
                elif arg in consts:
                    self.reads[module].add(consts[arg])
                elif "+" in arg:
                    head = arg.split("+", 1)[0].strip()
                    tail = arg.split("+", 1)[1].strip()
                    prefix = local.get(head) or consts.get(head)
                    if prefix and tail.startswith('"') and tail.endswith('"'):
                        self.reads[module].add(prefix + tail.strip('"'))
                    elif prefix:
                        self.prefixes[module].add(prefix)
            self.reads.setdefault(module, set())
        for module, classes in raw_imports.items():
            self.imports[module] = {class_to_module[c] for c in classes if c in class_to_module}
        self.modules = sorted(set(self.reads) | set(self.prefixes))

    def _direct(self, module: str, element: str) -> tuple[bool, bool]:
        certain = element in self.reads.get(module, set())
        possible = any(element.startswith(p) for p in self.prefixes.get(module, set()))
        return certain, possible

    def impact(self, element: str) -> Impact:
        certain: set[str] = set()
        possible: set[str] = set()
        for module in self.modules:
            c, p = self._direct(module, element)
            for lib in self.imports.get(module, set()):
                lc, lp = self._direct(lib, element)
                c, p = c or lc, p or lp
            if c:
                certain.add(module)
            elif p:
                possible.add(module)
        return Impact(frozenset(certain), frozenset(possible))

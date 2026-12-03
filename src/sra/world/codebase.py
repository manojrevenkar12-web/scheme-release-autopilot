"""The platform's source code, generated per seed, and the truth of which module depends on which element.

A module refers to an element in one of three ways: a literal path, a constant from the shared Paths class, or a path
built at runtime from a prefix. The truth does not care how; the code index has to."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .. import config
from ..domain import Element
from ..rng import keyed


@dataclass(frozen=True)
class Codebase:
    files: dict[str, str]  # path -> source text, what a repository scan sees
    reads: dict[str, frozenset[str]]  # module -> elements it reads directly (truth)
    imports: dict[str, tuple[str, ...]]
    services: dict[str, str]

    def depends(self, module: str, element: str) -> bool:
        if element in self.reads[module]:
            return True
        return any(element in self.reads[lib] for lib in self.imports[module])

    def impacted(self, element: str) -> frozenset[str]:
        return frozenset(m for m in self.reads if self.depends(m, element))


def _const(element_id: str) -> str:
    msg, path = element_id.split(":", 1)
    return re.sub(r"[^A-Z0-9]+", "_", f"{msg}_{path}".upper()).strip("_")


def _class(module: str) -> str:
    return "".join(p.capitalize() for p in module.split("-"))


def build_codebase(seed: int, catalog: dict[str, Element]) -> Codebase:
    w = config.world()["codebase"]
    mix = w["reference_mix"]
    kinds = list(mix)
    probs = [mix[k] for k in kinds]
    modules: dict[str, dict[str, Any]] = {**{k: {**v, "imports": []} for k, v in w["libraries"].items()}, **w["modules"]}
    reads: dict[str, frozenset[str]] = {}
    imports: dict[str, tuple[str, ...]] = {}
    services: dict[str, str] = {}
    files: dict[str, str] = {}
    paths_class: dict[str, str] = {}
    for name, spec in modules.items():
        patterns = [re.compile(p) for p in spec["reads"]]
        els = frozenset(e for e in catalog if any(p.search(e) for p in patterns))
        reads[name] = els
        imports[name] = tuple(spec.get("imports", []))
        services[name] = str(spec["service"])
        rng = keyed(seed, "source", name)
        pkg = f"com.getnet.platforms.{str(spec['service']).replace('-', '')}.{name.replace('-', '')}"
        lines = [f"package {pkg};", ""]
        lines += [f"import com.getnet.platforms.common.{lib.replace('-', '')}.{_class(lib)};" for lib in imports[name]]
        lines += ["import com.getnet.platforms.common.paths.Paths;", "", f"public final class {_class(name)} {{"]
        body: list[str] = []
        prefixes: dict[str, str] = {}
        for e in sorted(els):
            how = str(rng.choice(kinds, p=probs))
            if how == "literal":
                body.append(f'    m.read("{e}");')
            elif how == "constant":
                c = _const(e)
                paths_class[c] = e
                body.append(f"    m.read(Paths.{c});")
            else:
                parent = e.rsplit("/", 1)[0]
                key = "P_" + _const(parent)
                prefixes[key] = parent + "/"
                body.append(f'    m.read({key} + m.fieldFor("{_const(e)[-6:].lower()}"));')
        lines += [f'  private static final String {k} = "{v}";' for k, v in sorted(prefixes.items())]
        lines += ["", "  void apply(Message m) {"] + body + ["  }"]
        lines += [f"  void delegate(Message m) {{ {_class(lib)}.apply(m); }}" for lib in imports[name]]
        lines += ["}", ""]
        files[f"{services[name]}/{name}/src/main/java/{_class(name)}.java"] = "\n".join(lines)
    plines = ["package com.getnet.platforms.common.paths;", "", "public final class Paths {"]
    plines += [f'  public static final String {k} = "{v}";' for k, v in sorted(paths_class.items())]
    plines += ["}", ""]
    files["common/paths/src/main/java/Paths.java"] = "\n".join(plines)
    return Codebase(files, reads, imports, services)

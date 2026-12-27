"""The reference compiler reads the library and the compiler first in a build from source: no const parameter but `usize`.

A pull request's checks start from a finished compiler, so without this test only the daily build from source would show it.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIBRARY = ("core", "os", "access", "heap", "global", "alloc", "std")
# A string or a character comes first, so that "/*" in the compiler's own reader starts no comment.
COMMENT = re.compile(r'''"(?:\\.|[^"\\])*"|'(?:\\.[^'\n]*|[^'\\\n])'|(//[^\n]*|/\*.*?\*/)''', re.S)
PARAMETER = re.compile(r"(?:[<,(]|\)[+*?])\s*const\s+(\$?\w+)\s*:\s*([\w:]+)\s*(?=[,>=)])")


def others(text):
    code = COMMENT.sub(lambda m: " " if m[1] else m[0], text)
    return [f"{name}: {kind}" for name, kind in PARAMETER.findall(code) if kind != "usize"]


def sources(root):
    for crate in LIBRARY:
        yield from sorted((root / "rattle/library" / crate / "src").rglob("*.rt"))
    for path in sorted((root / "rattle/compiler").rglob("*.rt")):
        parts = path.relative_to(root).parts
        if "src" in parts and "tests" not in parts:
            yield path


class LibraryConsts(unittest.TestCase):
    def test_a_parameter_of_another_type_is_found(self):
        self.assertEqual(others("fn a<T, const N: usize, const S: i32>() {}\n// <const X: u8>\nstruct B<const C: bool = true>;\nstruct D<const I: core::ffi::c_int>;\n"
                                "fn $n<$($l: Lane,)+ const N: i32>() {}\nimpl<$(const $k: i8)?> A {}"),
                         ["S: i32", "C: bool", "I: core::ffi::c_int", "N: i32", "$k: i8"])

    def test_comments_hide_nothing_and_add_nothing(self):
        self.assertEqual(others('/* (const A: i32) */ let s = "/*"; fn f</* note */ const B: i8>() {} // <const C: u8>\n/* */'),
                         ["B: i8"])

    def test_every_const_parameter_is_a_usize(self):
        found = [(path, name) for path in sources(ROOT) for name in others(path.read_text(encoding="utf-8"))]
        self.assertEqual([f"{path.relative_to(ROOT)}: {name}: write `usize`; rattle/reference reads no other type"
                          for path, name in found], [])


if __name__ == "__main__":
    unittest.main()

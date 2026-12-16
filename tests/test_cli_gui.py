import pytest

from refcollect.cli import build_parser


def test_gui_subcommand_parses():
    assert build_parser().parse_args(["gui"]).cmd == "gui"


def test_gui_module_imports():
    pytest.importorskip("tkinter")
    import refcollect.gui as g
    assert g.VIEW_LABELS and g.ORIENTATIONS

import gc
import warnings
from pathlib import Path

from modules import visual


def test_get_icon_mapping_three_slot_atlas(monkeypatch):
    monkeypatch.setattr(visual, "_ICON_ATLAS_WIDTH", 192)
    mapping = visual._get_icon_mapping()
    assert set(mapping.keys()) == {"wind", "port", "ship"}
    assert mapping["wind"]["x"] == 0
    assert mapping["port"]["x"] == 64
    assert mapping["ship"]["x"] == 128


def test_get_icon_mapping_two_slot_atlas(monkeypatch):
    monkeypatch.setattr(visual, "_ICON_ATLAS_WIDTH", 128)
    mapping = visual._get_icon_mapping()
    assert set(mapping.keys()) == {"wind", "ship"}
    assert mapping["wind"]["x"] == 0
    assert mapping["ship"]["x"] == 64


def test_get_icon_mapping_single_slot_atlas_maps_both_to_same_slot(monkeypatch):
    monkeypatch.setattr(visual, "_ICON_ATLAS_WIDTH", 64)
    mapping = visual._get_icon_mapping()
    assert mapping["wind"] == mapping["ship"]


def test_get_icon_mapping_none_width_falls_back_to_single_slot(monkeypatch):
    monkeypatch.setattr(visual, "_ICON_ATLAS_WIDTH", None)
    mapping = visual._get_icon_mapping()
    assert mapping["wind"] == mapping["ship"]


def test_ensure_icon_atlas_builds_atlas_from_asset_files(tmp_path, monkeypatch):
    static_dir = tmp_path / "static"
    monkeypatch.setattr(visual, "_STATIC_DIR", static_dir)
    # _ASSETS_DIR points at the real project assets, which contain the
    # three source PNGs (wind-turbine.png, port.png, statek.png).
    assert visual._ASSETS_DIR.exists()

    ok = visual._ensure_icon_atlas()

    assert ok is True
    atlas_path = static_dir / "icons.png"
    assert atlas_path.exists()
    assert atlas_path.stat().st_size > 0


def test_ensure_icon_atlas_is_idempotent_when_file_exists(tmp_path, monkeypatch):
    static_dir = tmp_path / "static"
    static_dir.mkdir()
    atlas_path = static_dir / "icons.png"
    atlas_path.write_bytes(b"not-a-real-png-but-present")
    monkeypatch.setattr(visual, "_STATIC_DIR", static_dir)

    ok = visual._ensure_icon_atlas()

    assert ok is True
    # file untouched, no rebuild attempted
    assert atlas_path.read_bytes() == b"not-a-real-png-but-present"


def test_get_icon_atlas_url_returns_none_when_not_ready(tmp_path, monkeypatch):
    static_dir = tmp_path / "static"
    monkeypatch.setattr(visual, "_STATIC_DIR", static_dir)
    monkeypatch.setattr(visual, "_ICON_ATLAS_READY", False)
    assert visual._get_icon_atlas_url() is None


def test_get_icon_atlas_url_returns_path_when_ready(tmp_path, monkeypatch):
    static_dir = tmp_path / "static"
    static_dir.mkdir()
    (static_dir / "icons.png").write_bytes(b"fake")
    monkeypatch.setattr(visual, "_STATIC_DIR", static_dir)
    monkeypatch.setattr(visual, "_ICON_ATLAS_READY", True)

    url = visual._get_icon_atlas_url()

    assert url == str(static_dir / "icons.png")
    assert Path(url).exists()


# ---------- ikony muszą mieć przezroczyste tło (regresja: jasne kwadraty na mapie) ----------


def _slots(atlas_path):
    from PIL import Image

    im = Image.open(atlas_path).convert("RGBA")
    return [im.crop((i * 64, 0, i * 64 + 64, 64)) for i in range(im.size[0] // 64)]


def test_atlas_icons_have_transparent_background_and_opaque_glyph(tmp_path, monkeypatch):
    monkeypatch.setattr(visual, "_STATIC_DIR", tmp_path / "static")
    assert visual._ensure_icon_atlas()
    slots = _slots(tmp_path / "static" / "icons.png")
    assert len(slots) == 3
    for slot in slots:
        alpha = slot.getchannel("A")
        # narożniki (tło) przezroczyste, a w ikonie jest sporo nieprzezroczystych pikseli
        for xy in [(0, 0), (63, 0), (0, 63), (63, 63)]:
            assert alpha.getpixel(xy) == 0, f"nieprzezroczyste tło w narożniku {xy}"
        opaque = sum(1 for a in alpha.get_flattened_data() if a > 200)
        assert 80 < opaque < 64 * 64 * 0.8


def test_glyph_keeps_aspect_ratio_and_centers(tmp_path):
    from PIL import Image, ImageDraw

    src = Image.new("L", (400, 100), 255)  # szeroki obrazek z czarnym prostokątem
    ImageDraw.Draw(src).rectangle((100, 25, 300, 75), fill=0)
    p = tmp_path / "g.png"
    src.save(p)
    out = visual._glyph_to_rgba(p)
    assert out.size == (64, 64)
    box = out.getchannel("A").point(lambda a: 255 if a > 128 else 0).getbbox()
    # prostokąt 4:1 po przycięciu: szerokość wypełnia slot, wysokość ~1/4, wyśrodkowana pionowo
    assert box[2] - box[0] >= 56 and (box[3] - box[1]) < 24
    assert abs((box[1] + box[3]) / 2 - 32) <= 2


def test_stale_atlas_version_is_rebuilt(tmp_path, monkeypatch):
    from PIL import Image

    static_dir = tmp_path / "static"
    static_dir.mkdir()
    Image.new("RGBA", (192, 64), (255, 255, 255, 255)).save(static_dir / "icons.png")  # stary atlas, bez wersji
    monkeypatch.setattr(visual, "_STATIC_DIR", static_dir)
    assert visual._ensure_icon_atlas()
    corner = Image.open(static_dir / "icons.png").convert("RGBA").getpixel((0, 0))
    assert corner[3] == 0


def test_reading_current_atlas_closes_the_file():
    visual._ensure_icon_atlas()  # pierwsze wywołanie może dopiero zbudować atlas
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ResourceWarning)
        visual._ensure_icon_atlas()
        gc.collect()
    assert [str(w.message) for w in caught if "icons.png" in str(w.message)] == []


def test_turbine_glyph_is_thick_enough_to_read_on_the_map(tmp_path, monkeypatch):
    from PIL import Image

    monkeypatch.setattr(visual, "_STATIC_DIR", tmp_path)
    assert visual._ensure_icon_atlas()
    alpha = Image.open(tmp_path / "icons.png").crop((0, 0, 64, 64)).getchannel("A")
    assert sum(1 for a in alpha.get_flattened_data() if a > 200) >= 500


def test_unwritable_static_folder_does_not_crash_the_app(tmp_path, monkeypatch):
    blocker = tmp_path / "static"
    blocker.write_text("plik zamiast katalogu")
    monkeypatch.setattr(visual, "_STATIC_DIR", blocker)

    assert visual._ensure_icon_atlas() is False

from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageChops

from app.qr import (
    QR_SAFE_MARGIN_PX,
    credential_hash_to_bytes32_hex,
    make_blockchain_verification_url,
    overlay_qr_on_badge,
    _load_text_overlay_font,
)


def _make_plain_png(size: tuple[int, int] = (400, 300), color=(255, 255, 255, 255)) -> bytes:
    image = Image.new("RGBA", size, color=color)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _rgb_difference_bbox(left: Image.Image, right: Image.Image):
    return ImageChops.difference(left.convert("RGB"), right.convert("RGB")).getbbox()


def test_credential_hash_to_bytes32_hex_accepts_sha256_prefix():
    assert credential_hash_to_bytes32_hex("sha256:" + "AB" * 32) == "0x" + "ab" * 32


def test_credential_hash_to_bytes32_hex_accepts_existing_bytes32():
    assert credential_hash_to_bytes32_hex("0x" + "CD" * 32) == "0x" + "cd" * 32


def test_credential_hash_to_bytes32_hex_rejects_invalid_values():
    assert credential_hash_to_bytes32_hex("sha256:not-hex") is None
    assert credential_hash_to_bytes32_hex("0x1234") is None
    assert credential_hash_to_bytes32_hex("") is None


def test_make_blockchain_verification_url_builds_static_verifier_url():
    url = make_blockchain_verification_url(
        "https://obadgens.example/blockchain/verify/",
        11155111,
        "0x0000000000000000000000000000000000000001",
        "sha256:" + "ab" * 32,
    )

    assert url == (
        "https://obadgens.example/blockchain/verify/#/evm/11155111/"
        "0x0000000000000000000000000000000000000001/"
        "0x" + "ab" * 32
    )


def test_make_blockchain_verification_url_rejects_incomplete_or_invalid_values():
    assert make_blockchain_verification_url("", 11155111, "0x0000000000000000000000000000000000000001", "sha256:" + "ab" * 32) is None
    assert make_blockchain_verification_url("https://verify.obadgens.example", None, "0x0000000000000000000000000000000000000001", "sha256:" + "ab" * 32) is None
    assert make_blockchain_verification_url("https://verify.obadgens.example", 11155111, "not-an-address", "sha256:" + "ab" * 32) is None
    assert make_blockchain_verification_url("https://verify.obadgens.example", 11155111, "0x0000000000000000000000000000000000000001", "bad-hash") is None


def test_overlay_qr_on_badge_custom_position_returns_modified_png():
    source_png = _make_plain_png()

    result_png = overlay_qr_on_badge(
        source_png,
        "https://tests.obadgens.local/verify/qr/custom-position",
        placement="custom",
        size_ratio=0.22,
        offset_x=40,
        offset_y=50,
    )

    with Image.open(BytesIO(source_png)) as source_image, Image.open(BytesIO(result_png)) as result_image:
        source = source_image.convert("RGBA")
        result = result_image.convert("RGBA")

    assert result.size == source.size
    assert result.format is None  # converted image, loaded successfully from a PNG payload
    assert _rgb_difference_bbox(source, result) is not None

    expected_qr_area = result.crop((40, 50, 180, 190))
    assert _rgb_difference_bbox(
        Image.new("RGBA", expected_qr_area.size, (255, 255, 255, 255)), expected_qr_area
    ) is not None


def test_overlay_qr_on_badge_custom_position_respects_safe_margin():
    source_png = _make_plain_png(size=(400, 300))

    result_png = overlay_qr_on_badge(
        source_png,
        "https://tests.obadgens.local/verify/qr/safe-margin",
        placement="custom",
        size_ratio=0.22,
        offset_x=0,
        offset_y=0,
    )

    with Image.open(BytesIO(source_png)) as source_image, Image.open(BytesIO(result_png)) as result_image:
        source = source_image.convert("RGBA")
        result = result_image.convert("RGBA")

    unsafe_corner = result.crop((0, 0, QR_SAFE_MARGIN_PX, QR_SAFE_MARGIN_PX))
    source_corner = source.crop((0, 0, QR_SAFE_MARGIN_PX, QR_SAFE_MARGIN_PX))
    assert _rgb_difference_bbox(source_corner, unsafe_corner) is None

    safe_area = result.crop((QR_SAFE_MARGIN_PX, QR_SAFE_MARGIN_PX, 180, 190))
    assert _rgb_difference_bbox(
        Image.new("RGBA", safe_area.size, (255, 255, 255, 255)), safe_area
    ) is not None


def test_overlay_qr_on_badge_custom_position_is_clamped_to_badge_bounds():
    source_png = _make_plain_png(size=(220, 180))

    result_png = overlay_qr_on_badge(
        source_png,
        "https://tests.obadgens.local/verify/qr/clamped-position",
        placement="custom",
        size_ratio=0.5,
        offset_x=10_000,
        offset_y=10_000,
    )

    with Image.open(BytesIO(result_png)) as result_image:
        result = result_image.convert("RGBA")

    assert result.size == (220, 180)
    bottom_right_area = result.crop((120, 80, 220, 180))
    assert _rgb_difference_bbox(
        Image.new("RGBA", bottom_right_area.size, (255, 255, 255, 255)), bottom_right_area
    ) is not None


def test_text_overlay_font_loader_caches_fonts():
    _load_text_overlay_font.cache_clear()

    first = _load_text_overlay_font("DejaVuSans", 16)
    second = _load_text_overlay_font("DejaVuSans", 16)

    assert first is second
    assert _load_text_overlay_font.cache_info().hits == 1
def test_version_is_semver():
    from pteditor import __version__

    parts = __version__.split(".")
    assert len(parts) == 3, f"版本号应为 x.y.z：{__version__}"
    assert all(part.isdigit() for part in parts)

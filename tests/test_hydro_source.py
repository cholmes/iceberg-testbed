import duckdb
import pytest

import hydro_source
import layout


def test_every_layer_maps_to_a_table_in_the_group():
    assert sorted(hydro_source.LAYERS) == sorted(layout.tables_in_group("hydrography"))


def test_the_zip_url_names_a_unit():
    assert hydro_source.ZIP_URL.format(unit="1803").endswith("NHDPLUS_H_1803_HU4_GDB.zip")
    assert len(hydro_source.UNITS) == 10


def test_every_bigint_cast_target_is_a_table_in_the_group():
    for name in hydro_source.BIGINT_CASTS:
        assert name in layout.tables_in_group("hydrography")


def test_the_vaa_casts_are_the_ten_the_design_names():
    assert set(hydro_source.BIGINT_CASTS["nhdplus-flowline-vaa"]) == {
        "NHDPlusID", "FromNode", "ToNode", "HydroSeq", "LevelPathI", "TerminalPa",
        "UpLevelPat", "UpHydroSeq", "DnLevelPat", "DnHydroSeq", "DnMinorHyd"}


def test_a_lossless_bigint_cast_names_every_column(tmp_path):
    con = duckdb.connect()
    con.execute("CREATE TABLE src AS SELECT 7.0::DOUBLE AS NHDPlusID, 'a' AS Name")
    select = hydro_source.cast_losslessly(con, "src", ["NHDPlusID"])
    assert 'CAST("NHDPlusID" AS BIGINT)' in select
    assert con.execute(f"SELECT {select} FROM src").fetchone() == (7, "a")


def test_a_lossy_bigint_cast_fails_naming_the_column(tmp_path):
    con = duckdb.connect()
    con.execute("CREATE TABLE src AS SELECT 1.5::DOUBLE AS NHDPlusID")
    with pytest.raises(SystemExit, match="NHDPlusID"):
        hydro_source.cast_losslessly(con, "src", ["NHDPlusID"])


def test_merging_the_watershed_layers_keeps_one_row_per_code(tmp_path):
    # two per-unit parquets, same HUC8 '18010101' twice with different LoadDate
    # and different vertex counts; merge keeps the later LoadDate
    (tmp_path / "out").mkdir()
    for unit, load_date in (("1801", "2024-01-01"), ("1802", "2025-06-01")):
        (tmp_path / unit).mkdir()
        duckdb.connect().execute(
            f"COPY (SELECT '18010101' AS HUC8, DATE '{load_date}' AS LoadDate, "
            f"'{unit}' AS VPUID) TO '{tmp_path / unit / 'wbd-hu8.parquet'}' (FORMAT PARQUET)")
    assert hydro_source.merge("wbd-hu8", parquet_dir=tmp_path, dest=tmp_path / "out") == 1
    out = tmp_path / "out" / "wbd-hu8.parquet"
    assert duckdb.connect().execute(
        f"SELECT VPUID FROM read_parquet('{out}')").fetchone()[0] == "1802"


def test_merging_everything_else_concatenates_every_unit(tmp_path):
    for unit in ("1801", "1802"):
        (tmp_path / unit).mkdir()
        duckdb.connect().execute(
            f"COPY (SELECT {unit} AS NHDPlusID) TO "
            f"'{tmp_path / unit / 'nhd-flowline.parquet'}' (FORMAT PARQUET)")
    (tmp_path / "out").mkdir()
    assert hydro_source.merge("nhd-flowline", parquet_dir=tmp_path, dest=tmp_path / "out") == 2


def test_merging_fcode_keeps_the_distinct_rows_of_one_unit(tmp_path):
    for unit in ("1801", "1802"):
        (tmp_path / unit).mkdir()
        duckdb.connect().execute(
            "COPY (SELECT * FROM (VALUES (1, 'a'), (1, 'a'), (2, 'b')) t(FCode, Description)) "
            f"TO '{tmp_path / unit / 'nhd-fcode.parquet'}' (FORMAT PARQUET)")
    (tmp_path / "out").mkdir()
    assert hydro_source.merge("nhd-fcode", parquet_dir=tmp_path, dest=tmp_path / "out") == 2


def test_download_is_a_noop_when_the_gdb_is_already_there(tmp_path):
    gdb = tmp_path / "NHDPLUS_H_1801_HU4_GDB.gdb"
    gdb.mkdir()
    assert hydro_source.download("1801", dest=tmp_path) == gdb


def test_main_requires_at_least_one_mode():
    with pytest.raises(SystemExit):
        hydro_source.main([])

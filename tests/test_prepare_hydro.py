from pathlib import Path

import duckdb

import build_hydro_attribute_tables
import layout
import prepare_hydro


def _fixture(tmp_path, monkeypatch, name, columns):
    """One merged parquet under a monkeypatched MERGED/PREPARED pair."""
    monkeypatch.setattr(prepare_hydro, "MERGED", tmp_path / "merged")
    monkeypatch.setattr(prepare_hydro, "PREPARED", tmp_path / "prepared")
    (tmp_path / "merged").mkdir()
    (tmp_path / "prepared").mkdir()
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    con.execute(
        f"COPY (SELECT {columns}) TO "
        f"'{tmp_path / 'merged' / (name + '.parquet')}' (FORMAT PARQUET)"
    )


GEOM = "ST_Point(-120.0, 38.0)::GEOMETRY('EPSG:4269') AS SHAPE"


def test_the_prepared_file_calls_its_geometry_column_geometry(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch, "nhdplus-sink", f"1 AS NHDPlusID, {GEOM}")
    out = prepare_hydro.prepare("nhdplus-sink")
    # DuckDB 2.0.1 only collapses a stored CRS back to its short "EPSG:4269"
    # form when spatial is explicitly LOADed on the reading connection, not
    # merely autoloaded -- true of the real merged files too, so a bare
    # `duckdb.connect()` here would see the full PROJJSON instead.
    reader = duckdb.connect()
    reader.execute("INSTALL spatial; LOAD spatial;")
    cols = reader.execute(f"DESCRIBE SELECT * FROM read_parquet('{out}')").fetchall()
    assert [c[0] for c in cols][-1] == "geometry"
    assert "EPSG:4269" in [c[1] for c in cols][-1]


def test_preparing_keeps_every_other_column_and_its_order(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch, "nhdplus-sink", f"1 AS a, 'x' AS b, {GEOM}")
    out = prepare_hydro.prepare("nhdplus-sink")
    cols = duckdb.connect().execute(
        f"DESCRIBE SELECT * FROM read_parquet('{out}')").fetchall()
    assert [c[0] for c in cols] == ["a", "b", "geometry"]


def test_a_table_with_no_geometry_is_copied_without_a_sort(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch, "nhd-fcode", "46006 AS FCode, 'Stream/River' AS Description")
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    assert prepare_hydro.source_geometry_column(
        con, prepare_hydro.MERGED / "nhd-fcode.parquet") is None
    out = prepare_hydro.prepare("nhd-fcode")
    assert out.exists()
    cols = duckdb.connect().execute(
        f"DESCRIBE SELECT * FROM read_parquet('{out}')").fetchall()
    assert [c[0] for c in cols] == ["FCode", "Description"]


def test_a_shape_named_geometry_column_is_also_found_and_renamed(tmp_path, monkeypatch):
    geom = "ST_Point(-120.0, 38.0)::GEOMETRY('EPSG:4269') AS Shape"
    _fixture(tmp_path, monkeypatch, "nhd-flowline", f"1 AS NHDPlusID, {geom}")
    out = prepare_hydro.prepare("nhd-flowline")
    cols = duckdb.connect().execute(f"DESCRIBE SELECT * FROM read_parquet('{out}')").fetchall()
    assert [c[0] for c in cols][-1] == "geometry"


# the 11 bboxes measured from build/hydro/merged on 2026-12-08/09, each with
# `SELECT ST_Extent_Agg(<geom>) ...` over the real merged file, read-only.
MEASURED_BBOXES = [
    (-124.42168471731298, 32.13997909386234, -114.6265093991837, 43.33624686606686),   # nhd-flowline
    (-124.40972872878984, 32.13297317408154, -114.61982813669408, 43.34272802543177),  # nhdplus-catchment
    (-124.39701309547627, 32.27728786656587, -114.76651850104969, 43.3000375327897),   # nhd-waterbody
    (-124.50120167864787, 32.46981823189202, -114.6836256626367, 42.9816861999505),    # nhd-area
    (-124.32323198413246, 32.4199336309278, -114.65570633247171, 43.304079732783464),  # nhdplus-sink
    (-124.90220439990043, 32.13300128241485, -109.76249144215029, 52.880653726252035), # wbd-hu2
    (-124.53512390463686, 32.13300128241485, -114.61976870231916, 44.297961343740724), # wbd-hu4
    (-124.53512390463686, 32.13300128241485, -114.61976870231916, 44.297961343740724), # wbd-hu6
    (-124.53512390463686, 32.13300128241485, -114.61976870231916, 43.342727509806764), # wbd-hu8
    (-124.53512390463686, 32.13300128241485, -114.61976870231916, 43.342727509806764), # wbd-hu10
    (-124.53512390463686, 32.13300128241485, -114.61976870231916, 43.342727509806764), # wbd-hu12
]


def test_the_hilbert_frame_covers_every_measured_bbox():
    fxmin, fymin, fxmax, fymax = prepare_hydro.CA_FRAME_BOUNDS
    assert len(MEASURED_BBOXES) == 11
    for xmin, ymin, xmax, ymax in MEASURED_BBOXES:
        assert fxmin <= xmin
        assert fymin <= ymin
        assert fxmax >= xmax
        assert fymax >= ymax


def test_convert_sh_asks_layout_for_the_location():
    text = Path("scripts/convert.sh").read_text()
    assert "layout.py --location" in text
    assert "/standalone/" not in text


def test_the_hydro_sources_file_lists_the_eleven_spatial_tables():
    rows = [l.split("\t")[0] for l in Path("scripts/sources-hydro.tsv").read_text().splitlines() if l.strip()]
    assert rows == [n for n in layout.tables_in_group("hydrography") if layout.is_spatial(n)]


def test_the_attribute_builder_covers_exactly_the_four_tables_with_no_geometry():
    assert set(build_hydro_attribute_tables.TABLES) == {
        "nhdplus-flowline-vaa", "nhdplus-flow", "nhdplus-eromma", "nhd-fcode"}

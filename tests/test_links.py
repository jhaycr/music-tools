import os

import pytest

from music_tools.links import Library, LinkError


@pytest.fixture
def lib(tmp_path):
    """General, Kids, Soundtracks and Family (another tool's output, excluded)."""
    for p in ("General/Copper Hollow/Far Shore (2002)/01 - Lantern Light.flac",
              "General/Copper Hollow/Far Shore (2002)/cover.jpg",
              "Soundtracks/Various Artists/Snowdrift (2013)/01 - Thaw.flac",
              "Kids/Various Artists/Story Songs/01 - Lantern Song.mp3",
              "Family/Copper Hollow/Far Shore (2002)/x.flac"):
        f = tmp_path / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"audio")
    (tmp_path / ".trash").mkdir()
    return Library(tmp_path, {"Family"})


def test_categories_leave_out_the_excluded_and_hidden(lib):
    assert lib.categories() == ["General", "Kids", "Soundtracks"]


def test_an_album_link_is_relative_and_shows_the_same_files(lib):
    link = lib.add("Soundtracks/Various Artists/Snowdrift (2013)", "Kids")
    p = lib.root / "Kids/Various Artists/Snowdrift (2013)"
    assert link.path == "Kids/Various Artists/Snowdrift (2013)" and link.kind == "album"
    assert os.readlink(p) == "../../Soundtracks/Various Artists/Snowdrift (2013)"
    assert (p / "01 - Thaw.flac").read_bytes() == b"audio"
    assert lib.links() == [link]


def test_an_artist_link_and_a_song_link(lib):
    a = lib.add("General/Copper Hollow", "Kids")
    assert a.kind == "artist" and os.readlink(lib.root / "Kids/Copper Hollow") == "../General/Copper Hollow"
    lib.remove(a.path)
    s = lib.add("General/Copper Hollow/Far Shore (2002)/01 - Lantern Light.flac", "Soundtracks")
    assert s.kind == "song"
    p = lib.root / s.path
    assert p.is_symlink() and not p.parent.is_symlink(), "the album folder above a song link is a real one"
    assert p.read_bytes() == b"audio"


def test_removing_a_song_link_removes_the_folders_it_made(lib):
    s = lib.add("General/Copper Hollow/Far Shore (2002)/01 - Lantern Light.flac", "Soundtracks")
    assert lib.remove(s.path) == "General/Copper Hollow/Far Shore (2002)/01 - Lantern Light.flac"
    assert not (lib.root / "Soundtracks/Copper Hollow").exists()
    assert (lib.root / "Soundtracks").is_dir(), "never the category itself"
    assert (lib.root / "General/Copper Hollow/Far Shore (2002)/01 - Lantern Light.flac").exists()


def test_removing_an_album_link_keeps_a_folder_that_holds_other_things(lib):
    lib.add("Soundtracks/Various Artists/Snowdrift (2013)", "Kids")
    lib.remove("Kids/Various Artists/Snowdrift (2013)")
    assert (lib.root / "Kids/Various Artists/Story Songs").is_dir()
    assert (lib.root / "Soundtracks/Various Artists/Snowdrift (2013)/01 - Thaw.flac").exists()


@pytest.mark.parametrize("source,category,why", [
    ("General", "Kids", "not a whole category"),
    ("General/Copper Hollow", "General", "already in General"),
    ("General/Nobody", "Kids", "does not exist"),
    ("General/Copper Hollow/Far Shore (2002)/cover.jpg", "Kids", "not a song"),
    ("General/Copper Hollow", "Family", "not a library category"),
    ("Family/Copper Hollow", "Kids", "not a library category"),
    ("General/../Family/Copper Hollow", "Kids", "not a path"),
    ("General/Copper Hollow", "Nowhere", "not a library category"),
])
def test_refusals(lib, source, category, why):
    with pytest.raises(LinkError, match=why):
        lib.add(source, category)


def test_a_real_folder_in_the_way_is_never_replaced(lib):
    (lib.root / "Kids/Copper Hollow").mkdir()
    with pytest.raises(LinkError, match="already a folder: link the albums inside it one by one"):
        lib.add("General/Copper Hollow", "Kids")
    lib.add("General/Copper Hollow/Far Shore (2002)", "Kids")  # the album, one by one, works


def test_nothing_is_linked_under_an_existing_link(lib):
    lib.add("General/Copper Hollow", "Kids")
    with pytest.raises(LinkError, match="Kids/Copper Hollow is already a link"):
        lib.add("General/Copper Hollow/Far Shore (2002)", "Kids")


def test_linking_a_link_links_what_it_points_at(lib):
    lib.add("Soundtracks/Various Artists/Snowdrift (2013)", "Kids")
    link = lib.add("Kids/Various Artists/Snowdrift (2013)", "General")
    assert link.target == "Soundtracks/Various Artists/Snowdrift (2013)"
    assert os.readlink(lib.root / link.path) == "../../Soundtracks/Various Artists/Snowdrift (2013)"


def test_only_links_are_removed(lib):
    with pytest.raises(LinkError, match="not a link"):
        lib.remove("General/Copper Hollow")
    assert (lib.root / "General/Copper Hollow").is_dir()


def test_links_made_by_hand_and_broken_ones_are_listed(lib):
    os.symlink("../General/Gone", lib.root / "Kids/Gone")
    os.symlink("../../../elsewhere", lib.root / "Kids/Various Artists/Out")
    [gone, out] = lib.links()
    assert (gone.path, gone.target, gone.broken) == ("Kids/Gone", "General/Gone", True)
    assert out.target == "" and out.broken
    lib.remove("Kids/Gone")  # a broken one can be removed


def test_search_finds_artists_and_albums_everywhere(lib):
    lib.add("Soundtracks/Various Artists/Snowdrift (2013)", "Kids")
    hits = {(h.path, h.link) for h in lib.search("snowd")}
    assert hits == {("Soundtracks/Various Artists/Snowdrift (2013)", None),
                    ("Kids/Various Artists/Snowdrift (2013)", "Soundtracks/Various Artists/Snowdrift (2013)")}
    assert [h.path for h in lib.search("copper")] == ["General/Copper Hollow"]

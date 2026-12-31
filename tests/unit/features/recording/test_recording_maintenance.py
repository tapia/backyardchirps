from pathlib import Path

import pytest

from backyardchirps.features.recording import maintenance

_MODEL_SIZE = 16
_LABELS_SIZE = 8
_ACOUSTIC_MODEL_SIZE = 32

# The shape of the published label CSV: an index column the rows are not already sorted
# by, a scientific name, and a class for another sound that is not a species at all.
_LABEL_CSV = (
    "ix,birdnet_id,scientific_name,common_name,taxon_group,common_name_es\n"
    "1,BN00002,Turdus merula,Common Blackbird,Aves,Mirlo comun\n"
    "0,BN00001,Erithacus rubecula,European Robin,Aves,Petirrojo europeo\n"
    "2,BN90106,Siren,Siren,Anthropogenic,Sirena\n"
)


class _FakeDownloads:
    """
    Stands in for the GitHub release, writing a file of the published size instead of
    fetching one. Records which URLs it was asked for.
    """

    def __init__(self) -> None:
        self.urls_seen: list[str] = []

    def download_file(self, url: str, destination: Path) -> None:
        self.urls_seen.append(url)
        size = _MODEL_SIZE if url == maintenance.github.GEOMODEL_MODEL_URL else _LABELS_SIZE
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"\0" * size)


@pytest.fixture
def downloads(monkeypatch: pytest.MonkeyPatch) -> _FakeDownloads:
    """
    Shrink the published sizes to something a test can write, and serve the files from
    memory rather than from the network.
    """
    fake = _FakeDownloads()
    monkeypatch.setattr(maintenance.github, "GEOMODEL_MODEL_SIZE", _MODEL_SIZE)
    monkeypatch.setattr(maintenance.github, "GEOMODEL_LABELS_SIZE", _LABELS_SIZE)
    monkeypatch.setattr(maintenance.github, "download_file", fake.download_file)
    return fake


def test_downloads_both_files_when_neither_is_there(tmp_path: Path, downloads: _FakeDownloads) -> None:
    written = maintenance.refresh_geomodel(
        model_destination=tmp_path / "geomodel.onnx",
        labels_destination=tmp_path / "geomodel_labels.txt",
    )

    assert written == ["geomodel.onnx", "geomodel_labels.txt"]
    assert downloads.urls_seen == [
        maintenance.github.GEOMODEL_MODEL_URL,
        maintenance.github.GEOMODEL_LABELS_URL,
    ]


def test_downloads_nothing_when_both_files_have_the_published_size(tmp_path: Path, downloads: _FakeDownloads) -> None:
    model = tmp_path / "geomodel.onnx"
    labels = tmp_path / "geomodel_labels.txt"
    model.write_bytes(b"\0" * _MODEL_SIZE)
    labels.write_bytes(b"\0" * _LABELS_SIZE)

    assert maintenance.refresh_geomodel(model_destination=model, labels_destination=labels) == []
    assert downloads.urls_seen == []


def test_replaces_a_file_of_a_different_size(tmp_path: Path, downloads: _FakeDownloads) -> None:
    """
    This is the upgrade path: a station carrying an earlier GeoModel has files of
    another size, and only those are fetched again.
    """
    model = tmp_path / "geomodel.onnx"
    labels = tmp_path / "geomodel_labels.txt"
    model.write_bytes(b"an earlier model of another size")
    labels.write_bytes(b"\0" * _LABELS_SIZE)

    written = maintenance.refresh_geomodel(model_destination=model, labels_destination=labels)

    assert written == ["geomodel.onnx"]
    assert downloads.urls_seen == [maintenance.github.GEOMODEL_MODEL_URL]
    assert model.stat().st_size == _MODEL_SIZE


class _FakeZenodo:
    """
    Stands in for the Zenodo record, writing a model of the published size instead of
    fetching one and serving the label CSV from memory. Counts what it was asked for.
    """

    def __init__(self) -> None:
        self.model_downloads = 0
        self.label_fetches = 0

    def download_file(self, url: str, destination: Path) -> None:
        self.model_downloads += 1
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"\0" * _ACOUSTIC_MODEL_SIZE)

    def fetch_labels_csv(self) -> str:
        self.label_fetches += 1
        return _LABEL_CSV


@pytest.fixture
def zenodo(monkeypatch: pytest.MonkeyPatch) -> _FakeZenodo:
    """
    Shrink the published model size to something a test can write, and serve both files
    from memory rather than from the network.
    """
    fake = _FakeZenodo()
    monkeypatch.setattr(maintenance.zenodo, "BIRDNET3_MODEL_SIZE", _ACOUSTIC_MODEL_SIZE)
    monkeypatch.setattr(maintenance.zenodo, "download_file", fake.download_file)
    monkeypatch.setattr(maintenance.zenodo, "fetch_labels_csv", fake.fetch_labels_csv)
    return fake


def test_writes_the_labels_again_when_the_model_changes(tmp_path: Path, zenodo: _FakeZenodo) -> None:
    """
    Line N of the label file names output class N, so labels kept from an earlier model
    would rename every species the new one reports. They are also written in the order
    of the CSV's own index column, and a class for another sound keeps its name.
    """
    model = tmp_path / "model.onnx"
    labels = tmp_path / "labels.txt"
    model.write_bytes(b"\0" * (_ACOUSTIC_MODEL_SIZE - 1))
    labels.write_text("Erithacus rubecula\n")

    written = maintenance.refresh_birdnet3_model(model_destination=model, labels_destination=labels)

    assert written == ["model.onnx", "labels.txt"]
    assert labels.read_text().splitlines() == ["Erithacus rubecula", "Turdus merula", "Siren"]


def test_writes_the_labels_when_only_they_are_missing(tmp_path: Path, zenodo: _FakeZenodo) -> None:
    model = tmp_path / "model.onnx"
    model.write_bytes(b"\0" * _ACOUSTIC_MODEL_SIZE)

    written = maintenance.refresh_birdnet3_model(model_destination=model, labels_destination=tmp_path / "labels.txt")

    assert written == ["labels.txt"]
    assert zenodo.model_downloads == 0


def test_leaves_the_acoustic_files_alone_when_the_model_is_current(tmp_path: Path, zenodo: _FakeZenodo) -> None:
    model = tmp_path / "model.onnx"
    labels = tmp_path / "labels.txt"
    model.write_bytes(b"\0" * _ACOUSTIC_MODEL_SIZE)
    labels.write_text("Erithacus rubecula\n")

    assert maintenance.refresh_birdnet3_model(model_destination=model, labels_destination=labels) == []
    assert zenodo.model_downloads == 0
    assert zenodo.label_fetches == 0

import logging
from pathlib import Path
from typing import cast

import numpy as np
import onnxruntime as ort

from backyardchirps.features.species.entity import Species

logger = logging.getLogger(__name__)


class GeoModel:
    """
    Given a latitude, longitude and BirdNET 48-week index, returns the species
    plausible at that place and time. BirdNet3Analyzer uses it as its location filter.
    """

    def __init__(self, model_path: Path, labels_path: Path) -> None:
        self._session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
        # The input and output tensor names are not documented, so read them from the
        # loaded model rather than hard-coding them.
        self._input_name: str = self._session.get_inputs()[0].name
        self._output_name: str = self._session.get_outputs()[0].name
        self._species_by_index: dict[int, Species] = self._load_labels(labels_path)

    def allowed_species(self, latitude: float, longitude: float, week_48: int, threshold: float) -> set[Species]:
        """
        The species whose occurrence probability at this location and week reaches
        threshold, resolved against the taxonomy.
        """
        return self.species_above(self.occurrence_scores(latitude, longitude, week_48), threshold)

    def occurrence_scores(self, latitude: float, longitude: float, week_48: int) -> np.ndarray:
        """
        The occurrence probability of every class at this location and week, in label
        order.

        allowed_species is the answer most callers want. This is for a caller covering
        many points and weeks, which is cheaper as one array kept at its element-wise
        maximum than as thousands of sets to union: the label list runs to many thousands
        of classes, so resolving it once at the end rather than once per call is the
        difference between seconds and minutes.
        """
        return self._run(latitude, longitude, week_48)

    def species_above(self, scores: np.ndarray, threshold: float) -> set[Species]:
        """
        The species whose score reaches threshold, resolved against the taxonomy. Takes
        the scores of a single run, or the maximum taken over several.
        """
        return {
            species
            for class_index, species in self._species_by_index.items()
            if float(scores[class_index]) >= threshold
        }

    def _run(self, latitude: float, longitude: float, week_48: int) -> np.ndarray:
        model_input = np.array([[latitude, longitude, week_48]], dtype=np.float32)
        outputs = self._session.run([self._output_name], {self._input_name: model_input})
        # The output has shape (1, num_classes); drop the batch dimension.
        return cast(np.ndarray, outputs[0][0])

    def _load_labels(self, labels_path: Path) -> dict[int, Species]:
        # Each row is "taxon_id\tscientific name\tcommon name". A name the taxonomy does
        # not know resolves to None and is dropped. Mammals and insects are not: the
        # taxonomy covers them, so they come back as species here and discard_non_birds
        # takes them out once something has actually been heard.
        species_by_index: dict[int, Species] = {}
        for class_index, raw_line in enumerate(labels_path.read_text().splitlines()):
            columns = raw_line.split("\t")
            if len(columns) < 2:
                continue
            species = Species.from_scientific_name(columns[1].strip())
            if species is not None:
                species_by_index[class_index] = species
        return species_by_index

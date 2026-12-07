"""DEM runs to processed training datasets and reference bands (topic 17).

``run_data_processing.process_datasets`` is the pipeline stage: it gates
the replicates (``integrity``), sets the time step from the trajectory
period (``period``), ranks the replicates and builds the bands (``bands``),
and writes the scaled (``scaling``), particle-split (``dataset``) training
data. ``frames``/``dataset``/``binning`` stay library code, imported
piecemeal by ``model`` and ``metrics``.
"""

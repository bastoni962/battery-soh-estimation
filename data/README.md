# Data

This project uses the public **NASA PCoE Li-ion Battery Data Set** (B. Saha and K. Goebel, 2007,
NASA Ames Prognostics Data Repository). It is not stored in this repository.

| Cell  | Records in file | Discharge cycles |
|-------|-----------------|------------------|
| B0005 | 616             | 168              |
| B0006 | 616             | 168              |
| B0007 | 616             | 168              |
| B0018 | 319             | 132              |

Get it with `python scripts/download_nasa_data.py`, or download "5. Battery Data Set" from the
[NASA PCoE data repository](https://www.nasa.gov/ames/intelligent-systems/pcoe/datasets/)
and place the files like this:

```
data/raw/B0005.mat
data/raw/B0006.mat
data/raw/B0007.mat
data/raw/B0018.mat
```

The notebooks write their intermediate files (per-cycle CSVs, normalized tables, NaN reports) next to the
`.mat` files. Those are ignored by git.

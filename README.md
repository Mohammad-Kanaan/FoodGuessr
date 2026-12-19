# FoodGuessr

A small image-classification and active-learning project: predict one of five
cuisine groups from a food photograph. Start with downloading and inspecting the
data, then build a simple baseline and compare active-learning sampling methods.

## Download the data

Tested with Python 3.9.13. Open PowerShell in the FoodGuessr repository folder:

```powershell
py -m pip install -r requirements.txt
py download_data.py
```

The script always saves inside this project's `data/` folder, regardless of your
PowerShell working directory. It shows download speed, archive verification and
extraction progress. Reading through a compressed archive can pause the image
counter while unrelated entries are skipped.

Downloads use four parallel connections by default. If you already started the
old single-connection downloader, stop it with Ctrl+C before running the updated
script. It keeps the existing contiguous `.part` file and downloads only the
remaining bytes. Try `py download_data.py --workers 8` if four connections remain
slow, or `--workers 1` for the original single-connection mode. More connections
help only when the server/network permits additional throughput. This option
does not change the subset, seed or manifest.

Parallel chunks are retained in `data/.download_chunks/` across interruptions,
then assembled and checksum-verified before being removed. Allow up to another
5 GB of temporary disk space while assembling a parallel download. Ctrl+C may
take up to the network timeout (60 seconds) to finish stopping worker requests.

The first run downloads the **full Food-101 archive (about 5 GB)**, then extracts
only our 10,000 selected images. Allow about 7 GB of free disk space. The archive
is kept to avoid downloading it again after an interrupted extraction. Once
complete, you may manually delete `data/food-101.tar.gz` to reclaim space.

Rerun the same command after interruption. Partial archive transfers resume if
the server supports HTTP ranges. If ranges are unsupported or a resume request
is ignored, the script stops and retains saved bytes.
Existing extracted images are verified and reused. A complete dataset is checked
locally without downloading the archive again. Do not run two copies simultaneously.

## Our subset

| Cuisine group | Food-101 dish categories | Images |
|---|---|---:|
| Italian | pizza, lasagna, risotto, tiramisu | 2,000 |
| Japanese | sushi, sashimi, ramen, takoyaki | 2,000 |
| French | escargots, macarons, creme_brulee, french_onion_soup | 2,000 |
| Mexican / Tex-Mex | tacos, guacamole, nachos, chicken_quesadilla | 2,000 |
| American-style | hamburger, hot_dog, baby_back_ribs, pulled_pork_sandwich | 2,000 |

Each dish contributes 300 training, 75 validation and 125 test images: **6,000
training, 1,500 validation and 2,500 test images overall**. Validation comes only
from the official training split. Our test images come only from the official
test split. Preserve these assignments in later notebooks.

Food-101 supplies **dish labels**. The cuisine mapping above is our simplified
project definition, based on culinary associations rather than image location or
authenticity. Evaluation measures this selected-dish task; it does not establish
generalization to every dish within those cuisines. Training images may have
noisy labels, as described by the dataset authors.

## Instructions

Run the project in this order:

1. `download_data.py` — reproduce the selected images and fixed splits.
2. `food_data_analysis.ipynb` — verify the dataset and inspect its contents.
3. `food_baseline.ipynb` — extract features and train the cuisine classifier.
4. `food_active_learning.ipynb` — reuse those features and compare sampling methods.

The setup files are this README, `download_data.py`, `requirements.txt`, and
`.gitignore`. `food_data_analysis.ipynb` is the first project notebook. Open it
in VS Code or Jupyter and run cells in order after downloading the data. Its six
sections cover completeness, balance, examples, quality, leakage and the baseline
plan. It saves only one additional artifact, `data/image_audit.csv`; its tables,
figures and answers stay in the notebook. No separate analysis helper modules or
artifact folders are required. Package versions appear in the notebook output.

Next, open `food_baseline.ipynb`. It predicts **cuisine directly from image pixels**
using frozen ResNet-18 features and logistic regression. It reuses the saved
training/validation/test assignments and compares against a majority reference.
Install a compatible PyTorch/TorchVision pair for your CPU/GPU if needed, then
install the requirements. Run the notebook in order; its first feature extraction
may download about 45 MB of pretrained weights. Training and validation feature
extraction displays progress. The completed feature cache and model bundle live
under `data/` and are ignored by Git. There are no extra helper modules.
Keep `EVALUATE_TEST=False` while developing. The final cells save the model,
demonstrate `predict_cuisine(image_path)`, and optionally evaluate the fixed test
set once choices are finalized. Do not load model bundles from untrusted sources.

Then open `food_active_learning.ipynb` to compare **random, least-confidence,
diversity and representative sampling** for the same cuisine targets. It reads
the baseline's existing feature cache and starts a fresh classifier for each
round; it never warm-starts the fully labeled baseline model. Defaults are 50
initial labels plus 200 queried labels, batches of 20 and three seeds. Curves,
paired gains over random and queried-cuisine counts are shown inline. One small
`data/active_learning_results.json` stores the configuration, selected image IDs
and scores. Test data stays reserved. Reruns recompute the experiment and
overwrite this results file.

The main generated files are:

```text
data/
  download_config.json       # source checksum, seed and dish mapping
  selection.json             # label mapping and manifest checksum
  manifest.csv               # selected IDs, labels, splits, paths and image hashes
  image_audit.csv            # analysis: readability, hashes and quality measurements
  active_learning_results.json # experiment configuration, query IDs and scores
  images/<cuisine>/<dish>/   # original JPEG bytes
  food-101.tar.gz            # reusable source archive
  torch_cache/              # pretrained encoder weights; ignored by Git
  baseline_features.npz      # train/validation features; ignored by Git
  cuisine_baseline.joblib    # fitted scaler/classifier and metadata; ignored by Git
```

Images, archives, temporary files, pretrained weights, feature caches and model
bundles are excluded by `.gitignore`. The small manifests and experiment results
record the dataset selection and evaluation. No absolute local paths or timestamps
enter the manifests. SHA-256 ranking with seed 42 selects
the same IDs independently of metadata ordering; the fixed archive MD5 identifies
the source bytes. Image SHA-256 hashes and the manifest checksum allow comparison.
The same script revision and seed reproduce the selection. `--seed 42` is the
explicit default; changing the seed in an existing dataset folder is rejected.

This repository is self-contained. The notebooks read `data/manifest.csv`, with
`image_path` interpreted relative to `data/`.

## Annotation and quality evaluation

Files are separated into `annotation/pilot/`, `annotation/main/` (AI simulation),
and [annotation/human/](annotation/human/README.md) (one completed human round).
The human folder contains the same 25 image tasks, a sanitized human export and
the human-quality summary. Its analysis stays separate from the AI simulation.

The AI annotation work is an **AI-generated fictional-profile simulation**:
the same assistant produced two role responses for each of five pilot images and
five role responses for each of 25 main images. These are not independent human
judgments. A separate single-human round has since been collected and evaluated
below. The AI role outputs are never counted as additional human annotators.

| Material | Pilot | Main |
|---|---|---|
| Profile definitions | [Alex and Robin](annotation/pilot/ai_profiled_pilot.json) | [Five AI profiles](annotation/main/ai_profiles.json) |
| Saved AI responses | [Pilot responses](annotation/pilot/ai_profiled_pilot.json) | [125 main responses](annotation/main/ai_annotations.json) |
| Label Studio import | [Pilot prediction import](annotation/pilot/ai_pilot_labelstudio_import.json) | [Main annotated import](annotation/main/ai_main_labelstudio_import.json) |
| Exported results | [Pilot export](annotation/pilot/pilot_tasks_export.json) | [Main export](annotation/main/main_tasks_export.json) |
| Executed analysis | [Pilot quality notebook](food_annotation_quality.ipynb) | [Main quality notebook](food_main_annotation_quality.ipynb) |
| Machine-readable findings | [Pilot summary](annotation/pilot/pilot_quality_summary.json) | [Main summary](annotation/main/main_quality_summary.json) |
| Hosted projects (login may be required) | [Pilot project 45](https://labelstudio.marcosbaez.com/projects/45/data) | [Main project 46](https://labelstudio.marcosbaez.com/projects/46/data) |

The shared [annotation specification](annotation/specification.md) contains label
definitions, decision rules, examples, the pilot review and guideline revisions.
The [Label Studio interface](annotation/label_config.xml) provides one image,
six single-choice responses (five cuisines plus Cannot determine), expandable
instructions and an optional comment. The specification distinguishes the performed
simulation from an unperformed human-study alternative.

### Reproduce the local analysis

After downloading the dataset, prepare the fixed validation sample:

```powershell
py annotation/prepare_tasks.py
```

This selects five pilot items, 25 main evaluation items and five control candidates.
It regenerates the private `annotation/reference.csv` and display images under
`data/annotation_images/`. Reference labels and control identities are excluded
from annotator-facing tasks. Control candidates require review and were not used
in the completed main simulation. Pilot and main evaluation images are distinct;
the final test set remains reserved.

Run all cells in `food_annotation_quality.ipynb` and then
`food_main_annotation_quality.ipynb`. Both read the committed export snapshots
without contacting Label Studio. Their tables, review figures, explanations and
summary JSON files are saved for inspection without rerunning. The main notebook
verifies imported responses against the authored AI results and checks image/profile
hashes. It measures raw pairwise agreement, reference matching and abstentions,
flags disagreements and insufficient evidence, and compares aggregation coverage.
Rerunning the analysis reproduces calculations from saved judgments, not a new
independent generation of the AI labels.

### Label Studio access and recreation

The main project's 25 display images are committed under `annotation/main/images/`.
The [unlabeled URL tasks](annotation/main/main_tasks_github.json) point to the exact
image commit, so local folder reorganization does not break their URLs. Import
this file into an empty project to start new labeling, or import
`annotation/main/ai_main_labelstudio_import.json` to recreate the recorded AI
simulation. Choose one task import, then paste `annotation/label_config.xml` into
Labeling Setup. Importing both files creates duplicate tasks. Each imported AI
annotation comment identifies its profile and explicitly states its AI origin.
The importing account does not represent five separate annotators.

To regenerate the existing public image sample and its original pinned URLs:

```powershell
py annotation/prepare_tasks.py --github-ref d171e6097ccac7182bd3db1abc0d98f185a58fca --github-image-path annotation/images
```

New commits containing images under the reorganized layout use the default
`--github-image-path annotation/main/images`. Forks can set
`--github-repo owner/repository`. URLs must refer to a public commit containing the
images. The original `annotation/main/main_tasks.json` instead contains 30
local-file tasks, including unreviewed controls; it requires local-file serving.

For pilot recreation on a shared server, upload the five neutral pilot images
identified by `annotation/pilot/pilot_tasks.json`. The
[pilot helper](annotation/pilot/add_ai_annotations.py) can attach marked AI
annotations to existing tasks using `--as-annotations --apply`, or export them
using `--export`. It previews writes by default and prompts for your server,
project and token. Tokens are not saved. Defaults refer to the original pilot task
IDs; use actual IDs in a new installation. See the specification for details.
Public export snapshots omit unnecessary account metadata; original raw exports
remain local and ignored by Git. Judge identity in the analysis is the AI profile
marker, not a user account. Raw exports should be reviewed before publication.

### Annotation results and limits

The pilot roles match on two of five responses (40%), including a shared abstention;
four images are flagged. The main simulation contains 125 marked AI annotations,
zero predictions and **76.8% raw pairwise agreement** across ten profile pairs.
Matching abstentions contribute to this score; the comparisons are not independent.
Eighteen of 25 images are flagged for disagreement or abstention. Two images contain
no visible food and remain in the batch rather than being silently replaced.

Majority voting requires at least three of five cuisine votes and resolves 16/25
images (64% coverage). Unanimous cuisine agreement resolves 7/25 (28%). Both match
all dataset references on resolved items, but unresolved items lower all-item
reference matching to 64% and 28%. Dataset references are not independently
adjudicated gold labels. These results do not establish human agreement, causal
quality improvements or general cuisine-recognition accuracy. Human feedback,
human adjudication and control review remain pending.

### Single-human annotation results

One person labeled the same 25 evaluation images once in
[human project 47](https://labelstudio.marcosbaez.com/projects/47/data).
The [human export](annotation/human/human_tasks_export.json),
[executed human quality notebook](food_human_annotation_quality.ipynb), and
[summary](annotation/human/human_quality_summary.json) remain separate from AI outputs.
Run the notebook after preparing the reference mapping; it requires no server or AI labels.

All 25 responses are complete. Nine match the mapped references (36% all-item
matching), 11 are abstentions, and five selected cuisines differ from the references.
Cuisine-response coverage is 56%; matching among those 14 responses is 64.3%.
Both no-food images received Cannot determine. The notebook includes per-cuisine
counts, a confusion plot with abstentions visible, image/hash checks and item review.
It does not calculate inter-annotator agreement, repeat consistency or crowd voting
for this one-person round. References are not adjudicated gold labels; prior AI
results were available, so blinding and a causal assistance comparison are not claimed.
Raw account details are kept only in the ignored private original. Human labels
have not been replaced by references or AI votes.

## Current validation results

The analysis verified 10,000 readable images, with no checksum mismatches or
byte-identical duplicates. The cuisine baseline achieved **77.4% validation
accuracy and 0.7734 macro-F1**, compared with 20% accuracy for the majority reference.

| Model / sampling method | Revealed training labels | Validation accuracy | Validation macro-F1 |
|---|---:|---:|---:|
| Fully labeled baseline | 6,000 | 77.40% | 0.7734 |
| Active learning: random | 250 | 67.51% | 0.6734 |
| Active learning: least confident | 250 | **69.24%** | **0.6927** |
| Active learning: diversity | 250 | 63.93% | 0.6389 |
| Active learning: representative | 250 | 68.49% | 0.6828 |

The active-learning rows are means over seeds 42, 43 and 44, after 50 initial
labels and 200 queries. They use a much smaller label budget than the fully
labeled baseline; the direct sampling comparison is between the four methods
at equal budgets. Least-confidence sampling had the best final mean score and
beat random for all three seeds. Representative sampling had the highest
normalized macro-F1 learning-curve area (0.6668), reflecting stronger performance
over the observed labeling interval. Diversity finished below random for every seed.

The notebooks show per-seed comparisons and standard deviations. Three seeds
provide an exploratory comparison, not proof of statistical significance.
These are **validation results**; the final test set remains unevaluated.
All splits contain the same 20 dish categories, so results concern new photos of
those dishes rather than general cuisine recognition for unseen dishes.

## Source and image rights

- [Food-101 homepage and paper](https://data.vision.ee.ethz.ch/cvl/datasets_extra/food-101/)
- [TorchVision source URL and archive checksum](https://github.com/pytorch/vision/blob/main/torchvision/datasets/food101.py)

Food-101: Lukas Bossard, Matthieu Guillaumin and Luc Van Gool, *Food-101 — Mining
Discriminative Components with Random Forests*, ECCV 2014. Images originate from
Foodspotting; downloading does not give this project ownership of their copyright.
The full dataset remains excluded from the code repository; the 25 selected
annotation display images are the small hosted sample described above. Their
inclusion does not transfer copyright or apply a code license to them. Consult
the source's terms before further redistribution.

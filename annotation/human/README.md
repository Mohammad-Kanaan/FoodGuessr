# Single-human annotation round

This folder is for one person's annotations of the same 25 evaluation images used
in the main AI simulation. The 25 human responses have been collected in project 47 and evaluated separately
from the AI profiles. The setup steps below document recreation of the round.

1. Create a separate Label Studio project named **FoodGuessr - Main - Human Annotation**.
2. Import [human_tasks.json](human_tasks.json), containing 25 unlabeled image URLs.
3. Paste the shared [label_config.xml](../label_config.xml) into Labeling Setup.
4. Verify 25 tasks, zero annotations and zero predictions before starting.
5. Label each image once. Do not consult AI answers or researcher references while labeling.
6. Export full JSON here as `human_tasks_export.json`.

Use the shared [specification](../specification.md). Record any previous exposure
to the images, AI responses or reference labels; do not claim a blinded round.
This is one human annotator, not repeated rounds or inter-annotator agreement.
Keep the original sample, including difficult or no-food images, and use Cannot
determine when appropriate. Keep these responses separate from AI role outputs.

`human_tasks.json` preserves the main task file's IDs, ordering and commit-pinned
image URLs. It contains no labels, predictions, control identities or profile metadata.
`py annotation/prepare_tasks.py`, run from the project root, regenerates it from
the main URL tasks. Image copies and interface definitions remain shared.

The sanitized [human_tasks_export.json](human_tasks_export.json) preserves every
human label and comment; the raw original is retained in the ignored
`../.private/human_tasks_export.raw.json`. The account was checked privately and
replaced with the documented pseudonym `human_A` in analysis metadata.

The executed [human quality notebook](../../food_human_annotation_quality.ipynb)
reports completion, reference matching, abstentions, per-cuisine patterns and
item review. It saves [human_quality_summary.json](human_quality_summary.json).
Nine of 25 responses match references, 11 are abstentions and five are differing
cuisine choices. Coverage is 56%; reference matching on cuisine responses is 64.3%.
No agreement or majority-vote metric is inferred from this single-human round.

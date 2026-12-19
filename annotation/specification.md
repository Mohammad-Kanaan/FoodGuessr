# FoodGuessr annotation specification

**Version:** 3 — AI pilot reviewed; prospective guideline clarifications.

**Status:** AI-profile pilot and 25-image main simulation imported, exported and analyzed. A separate single-human main round is also completed; human pilot feedback and control review remain pending. The single-annotator procedure below is an unperformed alternative.

**Recorded technical pilot:** The separate AI-profile simulation has been imported
and exported through Label Studio. Its [quality notebook](../food_annotation_quality.ipynb)
analyzes five tasks and ten explicitly marked AI annotation records, with zero
predictions and zero human annotations in the latest saved export. The
single-annotator procedure below remains a proposed human alternative and has not
been carried out. Simulated roles are not independent human participants.

The helper at `pilot/add_ai_annotations.py` has an `--as-annotations` mode that can also store these saved AI results directly
as annotation records on existing tasks, even if server predictions have been deleted.
Comments retain the AI profile, explicit AI-origin notice and saved-result checksum.
The authenticated account creates the records; no separate human annotators are
represented. Re-export after import and rerun the quality notebook; it handles
either storage form without counting copies as extra judgments.

Recorded projects: [pilot 45](https://labelstudio.marcosbaez.com/projects/45/data) and
[main 46](https://labelstudio.marcosbaez.com/projects/46/data). Login may be required.
Public export snapshots omit unnecessary account metadata while preserving task IDs,
annotation IDs, AI role markers and judgments; raw originals remain local.

This specification follows the annotation-design canvas structure. Decisions may
be revised after the pilot; changes and their reasons belong in the log below.

## 01. Application goal and human contribution

FoodGuessr predicts a cuisine group from a food photograph. People will label a
small sample so we can evaluate consistency, examine difficult images
and compare human, model and hybrid labeling. No model suggestions are shown
during this human-only annotation round.

## 02. Target concept

The target is the cuisine group best supported by the **main visible food**.
It is a visual judgment under the project definitions below, not a claim about
where the photograph was taken, who cooked it, or a dish's exclusive origin.
Food-101 supplies dish categories; its cuisine mapping is a comparison reference,
not an infallible answer for every photograph.

## 03. Annotation unit

One complete photograph receives one independent judgment from each annotator.
Do not draw boxes or label ingredients separately. For a meal with sides, judge
the dominant/main food. If several equally prominent foods suggest different
groups and there is no clear main food, choose **Cannot determine**.

## 04. Response schema and label definitions

Select exactly one option. Internal values will match the cuisine names already
used by the project; `cannot_determine` is an annotation abstention, not a sixth
cuisine target for the classifier.

| Visible label | Internal value | Definition and examples |
|---|---|---|
| Italian | `italian` | Foods associated with Italian cuisine, such as pizza, lasagna, risotto and tiramisu. |
| Japanese | `japanese` | Foods associated with Japanese cuisine, such as sushi, sashimi, ramen and takoyaki. |
| French | `french` | Foods associated with French cuisine, such as escargots, macarons, crème brûlée and French onion soup. |
| Mexican / Tex-Mex | `mexican_tex_mex` | Foods associated with Mexican or Tex-Mex cooking, such as tacos, guacamole, nachos and chicken quesadillas. |
| American-style | `american_style` | Foods grouped here as American-style, such as hamburgers, hot dogs, baby back ribs and pulled pork sandwiches. |
| Cannot determine | `cannot_determine` | The photograph does not provide enough evidence, the food is unfamiliar, more than one group is equally plausible, or none fits. |

An optional short comment can explain uncertainty. No internet search or model
assistance is allowed during the judgment. Choosing Cannot determine is preferable
to guessing without a reasonable visual basis.

## 05. Difficult and exceptional cases

- **Unfamiliar or shared food:** do not force a national attribution. Choose Cannot determine when the visible evidence does not distinguish the groups.
- **Recognizable dish versus generic cues:** use the listed cuisine mapping when the main dish is recognizable. Grilled meat, an egg in broth, or browned cheese alone does not establish a dish or cuisine. When its identity remains unclear, choose Cannot determine; do not infer the hidden food from the reference examples.
- **Sides and drinks:** prioritize the main food. A side salad, sauce or drink does not decide the cuisine on its own.
- **Packaging or shop displays:** judge recognizable food if possible. Packaging language, signs, people and restaurant decoration alone are insufficient evidence.
- **Poor visibility:** use Cannot determine if blur, darkness, occlusion or framing prevents a meaningful judgment.
- **No food or no suitable group:** choose Cannot determine and briefly explain if possible.
- **Image fails to load:** report the task ID to the organizer; this is a technical failure, not a cuisine judgment. Retry after it is fixed.

For an uncertain response, an optional comment should name the difficulty, such as
unfamiliar food, obscured main food or insufficient distinguishing cues. Comments
remain optional. These version 3 clarifications are prospective and have not been
tested in a new annotation round; the original pilot responses are unchanged.

## 06. Examples and boundaries

These are illustrative scenarios, not labels for the study's images.

| Scenario | Expected decision |
|---|---|
| A clearly recognizable plate of sushi rolls | Japanese |
| Clearly recognizable tacos with fillings in tortillas | Mexican / Tex-Mex |
| A clearly recognizable hamburger with fries | American-style; the main food determines the group |
| Browned food balls that could plausibly be several different dishes | Cannot determine unless there is sufficient distinguishing evidence |
| Shelves of packages whose contents cannot be identified | Cannot determine; printed language alone is insufficient |
| Two equally prominent foods with different cuisine associations | Cannot determine if neither is clearly the main food |

## 07. Annotator and repeated rounds

One person annotates the same images in two separate rounds using the same account.
Use the stable pseudonym `annotator_A` and record round 1 or round 2 separately.
Two rounds are not two annotators: the study measures **intra-annotator consistency**,
not inter-annotator agreement. This adaptation should be confirmed with the lecturer;
acceptance of the single-annotator alternative has not been established.

Record familiarity with the cuisine examples and the actual time between rounds.
Do not inspect the first round, references or model predictions before the second
round. Use a different image order and the longest practical gap, ideally overnight
if feasible. Memory effects remain possible and must be reported. Keep the same
guidelines across the two rounds; revise them only after the comparison.

## 08. Instructions and decision path

1. Read the label definitions before starting.
2. Look at the whole photograph and identify the main visible food.
3. Choose the cuisine group best supported by that food, using the definitions.
4. Choose Cannot determine when the evidence is insufficient or conflicting.
5. Add a short comment for an unclear case if useful, then submit once.

Do not consult the reference CSV, original dataset filenames or model predictions.
Do not revise a first-round answer after comparing it with the second round.

## 09. Context, bias and responsibilities

Annotators see only an opaque task ID, the photograph and the guidelines. Image
URLs use neutral filenames. Original IDs, cuisine/dish labels, split membership,
control status and model predictions stay in the researcher-only reference file.
Existing visible text within the photograph is not removed, but it should not be
used as the sole basis for a cuisine decision.

References and control identities must not be shared with participants before
collection finishes. Opaque filenames reduce accidental answer leakage; the
public dataset and sampling code do not provide security against deliberate lookup.
For a later main study, control candidates must be reviewed before use. If the
only annotator also reviews their reference answers, those controls cannot be
claimed to be blind checks of that person's performance. Record that exposure,
or have someone else verify controls if available. The pilot contains no controls.

## 10. Planned Label Studio interface

- One image, displayed large enough to inspect.
- Brief always-visible instructions and expandable definitions/examples.
- One required single-choice cuisine response, including Cannot determine.
- One optional comment field.

The task data fields are `example_id` and `image`; the planned response field is
`label`. The interface is saved in [label_config.xml](label_config.xml). Use one
project per round, with one annotation per task in each project. Use full/raw JSON
exports so individual judgments and round identity remain available for analysis.

## 11. Pilot, main sample and quality plan

| Phase | Images | Purpose |
|---|---:|---|
| Pilot | 5, one per reference cuisine | One person labels each image twice in separate rounds, then records feedback. |
| Main evaluation | 25, five per reference cuisine | Proposed follow-up: two rounds by the same person for consistency and pipeline comparisons, subject to acceptance of the adapted design. |
| Control candidates | 5, one per reference cuisine | Review before use, and document whether the annotator already knows the answers. |

All 35 source images are distinct and come from the existing **validation** split.
The baseline trained on a different split; the final test set remains reserved.
The main import mixes 25 evaluation images and five control candidates (30 tasks,
60 planned judgments across two single-annotator rounds). Pilot judgments are kept separate from main-study metrics.
Sampling is stratified by reference cuisine, not by dish, and is reproducible with seed 42.

During the pilot, note hesitation, unfamiliar foods, confusion between labels,
use of Cannot determine, loading problems and feedback about instructions.
Review the control candidates before the main round: their dataset references
are **not automatically verified gold labels**. Record any unsuitable candidate
and a reproducible replacement decision before collecting main judgments.

Planned analysis:

- Check completion and report Cannot determine responses.
- Calculate the fraction of items with matching responses across rounds; call this intra-annotator consistency. Treat Cannot determine as an explicit response category and also report abstention frequency.
- Report matching against the dataset reference, with abstentions counted as non-matches; also show cuisine-response coverage.
- Inspect disagreements and apparent reference-label problems.
- Use a consistency check to flag changed decisions for review. Control/reference matching is an additional diagnostic; five controls are a small sample and prior reference exposure must be disclosed.
- For an adapted aggregation strategy, retain a cuisine label only when the two rounds agree on it; otherwise mark the item unresolved for review. Matching Cannot determine responses remain abstentions. Compare first-round labels with this consensus rule using reference matching and coverage; do not describe it as independent crowd voting.
- Optionally compare model-only, human-only and confidence-routed labels on those same evaluation images, counting requested human judgments.

Control and pilot items are excluded from the main evaluation metrics. Review
must not use reference labels to manufacture apparent human agreement. Human labels
are collected without model suggestions; hybrid routing can be simulated afterward.

### Pilot and control-review log

The following observations come from the saved AI pilot and an assistant review
of its images and recorded rationales. They are not human participant feedback,
adjudicated labels, or evidence that a guideline revision improves agreement.

| Stage | Observation / feedback | Change and reason |
|---|---|---|
| Human pilot | No human judgments or usability feedback collected. | Remains pending; do not describe the AI roles as separate human annotators. |
| Control review | Pending | Pending |
| AI simulation technical check | Project 45: five existing tasks (304–308), ten marked AI annotation records, zero predictions. One response per role/image. All five display images load locally and match their recorded display hashes. | Preserve AI markers and the source export. The importing account is a record creator, not evidence of two human participants. Live browser behavior was not retested during this review. |
| Agreement and quality check | Matching responses on 2/5 images (40%): pizza and a shared abstention on the cheese-topped dish. Disagreement or any abstention flags 4/5 images. Five of ten responses are abstentions. | Retain flagged items for review. Matching abstentions do not produce an accepted cuisine label. |
| Reference matching | Alex matches 2/5 references; Robin matches 3/5. Every non-abstaining response matches its dataset reference, with respective coverage of 40% and 60%. | Report coverage with reference matching; references are not independently verified gold labels. |
| Guideline review, version 3 | Meat and broth may have weak distinguishing cues; the cheese crust obscures the main food. These concerns appear in the saved rationales and visual review. | Clarify recognizable dish versus generic cues and suggest naming the uncertainty in optional comments. Mirror the clarification in the local XML; label options and saved judgments stay unchanged. These edits are untested. |
| Interface review | The local XML requires one choice, offers abstention and an optional comment, and groups help in expandable panels. Images are readable locally. | Keep the interface structure. No measured completion times, loading failures or human usability findings are available. Upload the revised XML before a future round if it is adopted. |
| Aggregation | Available-vote aggregation resolves 4/5 images; strict non-abstaining consensus resolves 1/5. Both match all references on resolved items. | Use strict consensus as the conservative automatic acceptance rule; unresolved items require review. Available-vote results illustrate greater coverage from accepting one cuisine vote, not verified quality gains. |

### Item-level AI pilot review

| Task / image ID | Saved responses (Alex / Robin) | Image and rationale review | Decision |
|---|---|---|---|
| 304 / `fg_6117cc7b378f5f55` | Italian / Italian | A recognizable pizza; both rationales follow the listed example. | Retain the matching cuisine response. |
| 305 / `fg_7152f8adfa910ebf` | American-style / Cannot determine | Glazed meat with vegetables and sauce. Alex associates it with ribs; Robin considers those cues shared across cuisines. | Flag for review; explain recognizable dish versus generic preparation without forcing a cuisine from sauce or sides. |
| 306 / `fg_545023f77f7ff5eb` | Cannot determine / Japanese | Broth, halved eggs and toppings. Robin recognizes ramen; Alex's stipulated unfamiliarity leads to abstention. | Flag for review; retain unfamiliarity as a valid abstention reason. This does not measure real annotator knowledge. |
| 307 / `fg_b71970e2513445ed` | Cannot determine / Mexican / Tex-Mex | Topped chips, jalapeños and accompanying dips. Robin identifies nachos; Alex's recorded role response abstains. | Flag for review; a recognizable main dish can use its listed mapping, while dips alone are insufficient. |
| 308 / `fg_dcc5141a66369fb9` | Cannot determine / Cannot determine | Browned cheese covers much of the food; both rationales report an unclear underlying dish. The researcher reference identifies `escargots`, mapped to French. | Keep unresolved. The reference does not justify replacing either abstention or claiming that the dish is visually obvious. |

The review consulted researcher references after the recorded role responses.
It does not constitute a new blinded annotation round. No pilot label was changed
to match a reference. Before another round, choose the annotation source, review
control candidates, and record which guideline/interface version is used.

## Main-study AI-profile simulation

The five fictional role definitions are saved in [main/ai_profiles.json](main/ai_profiles.json).
Alex and Robin retain their pilot profiles; Mina, Sam and Casey add different
food familiarity and attention patterns. These are five AI role prompts, not
five human annotators or independently sampled reviewers.

| AI role | Relevant familiarity and decision style |
|---|---|
| `AI_RP_Alex` | Routine home cook; familiar Italian and American-style meals; concise, practical reasoning. |
| `AI_RP_Robin` | Curious food enthusiast; broader Japanese and Mexican / Tex-Mex familiarity; compares dish components. |
| `AI_RP_Mina` | Attentive home baker; stronger dessert familiarity; checks texture, layers and hidden fillings. |
| `AI_RP_Sam` | Methodical casual-meal cook; stronger tortilla-meal and sandwich familiarity; checks the main-food structure. |
| `AI_RP_Casey` | Cautious menu-photo editor; broad but shallow visual familiarity; checks cropping, occlusion and identifiable main food. |

All roles use the same version 3 guidelines and may select Cannot determine.
Familiarity is a stipulated role characteristic, not a measured ability or a
guarantee of accuracy. Do not prescribe mistakes, disagreement or a target class
balance. A brief rationale should identify visible evidence or the uncertainty.

The batch contains **25 evaluation images**, with five role responses per image
(125 simulated judgments). The five unreviewed control candidates are excluded.
The assistant viewed all 25 JPEGs and authored the role responses, saved in
[main/ai_annotations.json](main/ai_annotations.json). That file records the profile
and task-file hashes, per-image hashes, labels, rationales and source limitations.
Project reference metadata had appeared earlier in the conversation; the main
reference CSV was not consulted to select labels in this pass. Shared reasoning
and prior responses remained available, so neither independence nor blinding is claimed.

Two images contain no visible food: `fg_4f26ca93b574421e` shows restaurant signage,
and `fg_2251be6cb278eee6` shows a person and a branded balloon. All five roles
abstain on both. These images remain in the original sample, with no silent
replacement. Record them as content-quality review cases in the main analysis;
do not infer cuisine from signs or branding.

[main/ai_main_labelstudio_import.json](main/ai_main_labelstudio_import.json) contains
25 task objects, each with five explicitly marked AI annotation records. It is an
import payload, not a server export. Importing it creates tasks; use it for an
empty main-study project, not to attach labels to tasks that already exist.
Do not also import the unlabeled task JSON into that same project. If tasks already
exist, the responses need to be attached to their task IDs through the API instead.
No live Label Studio records were changed during local label preparation. The user
subsequently imported the batch into main project 46. Its export is saved as
`main/main_tasks_export.json`.

The executed [main quality notebook](../food_main_annotation_quality.ipynb) verifies
25 tasks, 125 unique AI responses, zero predictions and matching image/profile
hashes. All imported labels and rationales match the prepared simulation.
The shared importing account is not used as the role identity.

Raw agreement across ten profile pairs is **76.8%** over 250 image-role-pair
comparisons, including matching abstentions; those comparisons are not independent.
The disagreement-or-abstention review rule flags **18/25 images**, including the
two no-food cases. Alex, Robin, Mina, Sam and Casey respectively abstain on
16, 8, 14, 13 and 9 images. Their reference-match counts are 9, 17, 11, 12 and 16
out of 25; all non-abstaining responses match the mapped references. Coverage and
the non-independent simulation design limit interpretation of those conditional scores.

Majority aggregation requires at least **three of five cuisine votes**, retaining
16/25 images (64% coverage). Strict consensus retains 7/25 (28%). Both match every
reference on resolved items; ties, insufficient support and all-abstention cases
remain unresolved. References never break ties. These are exploratory comparisons,
not evidence of a causal improvement in quality. The notebook saves its findings
and per-item review flags to `main/main_quality_summary.json` without changing the
export or source labels. Human adjudication has not occurred.

The unperformed human study described above remains a separate alternative;
simulated role outputs do not establish human annotation collection.

## Single-human main round (completed)

The separate [human folder](human/README.md) contains `human/human_tasks.json`,
with the same 25 evaluation images, ordering and URLs as the AI main sample, and
no prefilled labels. One person annotated each image once in
[project 47](https://labelstudio.marcosbaez.com/projects/47/data). This is separate
from the unperformed two-round alternative above. The exported responses are
saved as `human/human_tasks_export.json`; unnecessary account details were removed
and the raw original retained locally. Every label and comment is preserved.
The original export contained one account, represented in analysis as `human_A`.

The executed [human notebook](../food_human_annotation_quality.ipynb) verifies
25 completed judgments, unique task/image mappings, no predictions, valid labels
and 25 readable image hashes. It uses no AI labels. Nine responses match the
mapped references (36% of all items); 11 are abstentions and five are differing
cuisine responses. Coverage is 56%; reference matching on the 14 selected cuisines
is 64.3%. Both no-food cases received guideline-consistent abstentions, even though
all-item reference matching counts them as non-matches.

The per-cuisine table and confusion plot keep abstentions visible. Five differing
cuisine choices and eleven abstentions give 16 review candidates. The references
for two images are pizza/Italian but the human selected American-style; two other
images have ribs/American-style references but were labeled Japanese or Mexican /
Tex-Mex. A heavily topped food with a quesadilla/Mexican / Tex-Mex reference was
labeled American-style. These are review observations, not proof that the human
was careless or that every reference is visibly unambiguous. No adjudication or
automatic correction has occurred.

One person and one round do not support inter-annotator agreement, repeatability
or majority voting. The original human judgment is retained; no AI vote is mixed
into a human consensus. Earlier AI outputs were available before the round;
actual consultation and prior reference exposure are not independently recorded,
so the round is not claimed to be blinded or a controlled assistance experiment.
The notebook saves `human/human_quality_summary.json`. Human pilot feedback and
control review remain unperformed.

## Preparing the sample

From the FoodGuessr repository folder:

```powershell
py annotation/prepare_tasks.py
```

The script creates `pilot/pilot_tasks.json`, `main/main_tasks.json` and shared
researcher-only `reference.csv`. Pilot exports, AI role results, the import helper
and quality summary belong in `pilot/`; main task files and the GitHub image copies
belong in `main/`. The interface and this specification remain shared. It puts neutral display copies under
`data/annotation_images/`, applying EXIF orientation, converting to RGB and removing
metadata. These copies are JPEG re-encodings, not byte-identical originals.
Source and display hashes are recorded separately. Original images are untouched.

JSON tasks use Label Studio local-file URLs relative to the project's `data/`
directory. A Label Studio installation must enable local-file serving with that
directory as its document root; shared-server setup is described below.
Import **only the task JSON**, never `reference.csv`. Each round covers all of its
tasks. The JSON files do not set annotation quotas by themselves.

The script checks hashes and reuses matching outputs. A different seed or changed
output is rejected rather than overwritten. Fix or archive the affected outputs
deliberately before preparing a revised study. After finalizing the pilot and
control review, record the specification version used for main collection.

## Shared-server pilot setup

For a shared Label Studio installation, upload the five neutral pilot JPEGs
through the Data Import UI. `data/annotation_images/pilot_upload/` is a convenience
folder containing copies of those five images. If recreating the study, identify
the pilot filenames from `pilot/pilot_tasks.json`; do not upload all 35 prepared images.
The original JSON's local-file URLs only work on a server with those files available.

In Labeling Setup, select **Code** and paste [label_config.xml](label_config.xml).
It uses the `$image` field created by direct image upload, so no additional
`example_id` field is required. Choice aliases preserve the project's internal
cuisine names in exported results. Save the project, open an actual task and check
the image, instructions, six single-choice options and optional comment field.

Preserve the opaque filenames: direct uploads add a server prefix, but the
`fg_` identifier remains in the image URL. Join exports to `reference.csv` using
that identifier when `data.example_id` is absent, rather than using Label Studio's
server-generated task IDs.

### Round 1

Rename the existing pilot project **FoodGuessr — Pilot — Round 1**. Use **one
annotation per task** (the default). If it was changed to two, reset it to one
using the same configuration helper. Label all five images once using the existing
account. Export full/raw JSON as `annotation/pilot/pilot_round1.json` and retain the
original responses. Do not review the references or compare with model predictions.

### Round 2

After the chosen gap, create **FoodGuessr — Pilot — Round 2**. Use the same account,
the same interface XML, one annotation per task, and upload the same five JPEGs
from `pilot_upload/`. Do not copy annotations from round 1. Visit the images in a
different order, without opening the first project's answers. Label each once,
then export full/raw JSON as `annotation/pilot/pilot_round2.json`.

### Record and review

Record the two project URLs, the common annotator pseudonym, round dates/times,
image order and any known prior exposure. Expected data is **five judgments per
round, ten judgments from one person overall**. Use the opaque image identifiers
to match items across projects; server task IDs will differ.

Only after both rounds, compare decisions and note difficulties in the pilot log.
Keep changed decisions rather than editing them to agree. Document any subsequent
guideline changes for the main study. Use pseudonyms and remove unnecessary
identifying information before publishing exports. The two rounds are a
consistency study and do not establish independent multi-annotator agreement.

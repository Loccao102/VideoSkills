# Shared Content Contract

Version: 1.0
Applies to: `bo-hoc-tam-ly` and `bo-hoc-tam-ly-longform`

This file is the shared source of truth for content planning across MindBull and Bò Học Tâm Lý. Both Skills MUST read and follow it before proposing, researching, scripting, or registering a new episode.

## 1. Two valid sources of Shorts

Short-form publishing has two intentionally supported sources:

1. `longform_derived`: a Short intentionally extracted from an existing Long-form episode using the Long-form Skill's chapter/beat slicing workflow. Keep `shortClips[]`, `sliceFromChapter`, `skipShort`, FFmpeg slicing, and zero-re-TTS/zero-re-ASR behavior where applicable.
2. `independent`: a standalone Short researched and scripted specifically for vertical short-form. It is not a cutdown, paraphrase, translation, or condensed version of an existing Long-form episode.

Both sources may be published alongside each other. Neither source replaces the other.

## 2. Channel and format ownership

| Channel | Long-form | Long-form-derived Shorts | Independent Shorts |
|---|---|---|---|
| MindBull (EN) | `bo-hoc-tam-ly-longform` | `bo-hoc-tam-ly-longform` | `bo-hoc-tam-ly-longform` may plan/register; use the independent short-form workflow |
| Bò Học Tâm Lý (VI) | `bo-hoc-tam-ly-longform` | `bo-hoc-tam-ly-longform` | `bo-hoc-tam-ly` |

The two Skills share content intelligence and ledger conventions; they do not share a requirement to use identical scripts, language, examples, or visual treatments.

## 3. Mandatory planning handshake

Before selecting a topic:
1. Read this contract and `content-ledger.schema.json`.
2. Read the shared ledger at `e:/Video/content-ledger/content-ledger.jsonl` if it exists.
3. Also inspect the Skill's existing episode folders/ledgers (including `e:/Video/episodes/`, `e:/Video/longform/`, and the Shorts `series_ledger.json` where available). The shared ledger supplements existing records; it does not replace them.
4. Compare the candidate against prior records using topic, angle, thesis, narrative/example, and evidence—not title similarity alone.
5. If the ledger is missing or inaccessible, say so. Do not claim cross-Skill deduplication was completed; continue only with a clearly stated local-history check or ask for the ledger location.

After a content item reaches script/production, register it. Update its status as it moves through production and publication. Do not register speculative ideas as published content.

## 4. Deduplication policy

- A broad topic may recur. A repeated topic is allowed when the angle, central thesis, narrative, and viewer takeaway are materially different.
- Independent Shorts must not substantially repeat an existing Long-form's central thesis, distinctive example/story, or key takeaway. If overlap is material, choose a different angle or explicitly propose it as a Long-form-derived Short instead.
- A Long-form-derived Short is an allowed intentional reuse of its parent episode. Register it with `source_type: "longform_derived"` and a valid `parent_episode_id`; do not flag it as a duplicate of that parent.
- Independent Shorts must be checked against both Long-form and all Shorts (independent and derived) across both channels. Cross-language translation or lightly reworded scripts are not a materially different angle.
- Long-form topics must be checked against existing independent Shorts. A Long-form may expand a related broad topic only when it contributes meaningful additional research, narrative, and depth; record the overlap note.
- Never force a duplicate merely to fill a schedule. Prefer a new topic.

## 5. Required ledger fields

Every produced/scripted item must record:
- `content_id`, `channel`, `format`, `source_type`
- `parent_episode_id` for derived Shorts (otherwise null)
- `topic`, `angle`, `thesis`, `key_evidence`, `narrative_fingerprint`
- `language`, `status`, `created_at`, `published_at` (nullable)

Use the schema in `content-ledger.schema.json`. The shared ledger is JSON Lines: one JSON object per line. Preserve existing records; update a record by rewriting that line, not by appending contradictory duplicates.

## 6. Skill-specific responsibilities

### `bo-hoc-tam-ly`
- Produces independent Vietnamese vertical Shorts for Bò Học Tâm Lý.
- Must consult Long-form records before topic selection.
- Must write `source_type: "independent"`, `format: "short"`, `channel: "bo-hoc-tam-ly"`.
- Must register its core angle/thesis/evidence and update status after production/publication.
- Does not create or remove Long-form-derived Shorts.

### `bo-hoc-tam-ly-longform`
- Produces bilingual Long-form episodes and their intentionally derived Shorts.
- Must consult independent Shorts before Long-form topic selection.
- Must preserve the existing `shortClips[]`/chapter slicing workflow.
- Register each Long-form as `format: "longform"`, `source_type: "original"`.
- Register each extracted Short separately as `format: "short"`, `source_type: "longform_derived"`, with `parent_episode_id` referencing the Long-form content ID.
- For MindBull independent Shorts, register them as `source_type: "independent"`; do not derive them from Long-form.

## 7. Safe behavior and compatibility

- Do not delete or disable existing episode ledgers, `series_ledger.json`, `shortClips[]`, chapter metadata, or rendering behavior.
- If older records lack fields, infer only what is explicit in their episode metadata; otherwise mark unknown rather than inventing details.
- Keep this shared contract language-neutral. Channel-specific voice, humor, research standards, TTS, art direction, and output requirements remain in each Skill.
- Before finalizing a new topic, report any meaningful overlap and explain why it is allowed or revise it.

# revops-ai-safety-net

Safety-net patterns for AI agents that read from and write to a CRM.

I run a fleet of AI agents on top of HubSpot in a B2B revenue team: they read sales calls, write cited notes back to deals, post a daily digest and flag risk. Building them taught me that the hard part is not the prompt. It is everything around it: knowing when a job silently stopped, refusing claims the model cannot back up, never trusting a write you did not read back, and not publishing a number that mixes things it should not.

This repository rebuilds those patterns from scratch, in plain Python with synthetic data, so they can be read, tested and reused. It contains no code or data from any employer.

## The four patterns

| Module | Problem it prevents | Rule |
|---|---|---|
| `heartbeat` | A scheduled job goes quiet and nobody notices | A slot only counts as present when a run in it **finished successfully**. A failed run is a failure, not a sign of life. |
| `citations` | An AI note states something no call ever said | Every claim must cite `[call:ID]`, and only calls the model was actually given. |
| `write_gate` | An agent writes to the CRM unchecked, or a write "succeeds" without landing | Dry run first, explicit approval token, read back every write, roll back the whole run if one fails, journal by run id. |
| `cohort` | A close rate that flatters the pipeline | Measure each cohort separately, only on deals old enough to have closed, and report the rate as a floor with the share still open. |

### Why these exist

- **Silence.** A fleet of scheduled jobs once stopped for four days because the scheduler failed, and no error reached anyone. The fix was a detector that lives outside what it watches. Its first version still had a blind spot: it marked a slot as present whenever a run had started, so about a week of failed runs looked healthy. Presence now requires success. The lesson: test a control by making it fire, not by watching it stay quiet.
- **Uncited claims.** Meeting summaries that sound right are the dangerous ones. Requiring a citation per line turns "sounds right" into "can be checked".
- **Writes.** APIs can answer "ok" for a write that never landed. Verifying the effect by reading the record back, not the return code, is what makes rollback trustworthy.
- **Close rates.** A headline rate that blends records imported from an old CRM with fresh campaign pipeline describes neither of them. Separating cohorts and waiting for maturity gave a lower, but true, number.

## Quickstart

```bash
python examples/demo.py          # runs all four patterns on synthetic data
pip install pytest && pytest     # 23 tests, standard library only
```

Example output, abridged:

```
=== 1. Silence detector ===
Sun 01 Mar: present
Mon 02 Mar: failed
Tue 03 Mar: missing
...
=== 4. Close rate by cohort, at maturity ===
naive won/(won+lost), pooled: 22.7%
 campaign: floor 11.0% of 400 matured deals, 26% without outcome
 imported: floor 41.7% of 120 matured deals, 0% without outcome
```

## Using it with HubSpot

`safety_net.hubspot.HubSpotNotesCRM` is a minimal adapter for the CRM v3 notes API (standard library only, private app token in `HUBSPOT_TOKEN`). It plugs into the write gate:

```python
from safety_net import PlannedWrite, WriteGate
from safety_net.hubspot import HubSpotNotesCRM

gate = WriteGate(HubSpotNotesCRM())
plan = gate.plan([PlannedWrite(deal_id, note_text)])
print(plan.preview())               # review first, nothing is written
gate.apply(plan, approval_token)    # the token from the preview you approved
```

The adapter is a thin example and is not exercised by the test suite. Check the association type and how your portal stores note bodies before pointing it at real data, and always start with the dry run.

## Layout

```
src/safety_net/
  heartbeat.py    silence detection for scheduled jobs
  citations.py    citation validator for AI-written notes
  write_gate.py   dry run, approval, read-back verification, rollback
  cohort.py       close rate by cohort at maturity
  crm.py          CRM protocol and an in-memory fake
  hubspot.py      minimal HubSpot notes adapter
tests/            pytest suite
examples/demo.py  end-to-end demo
```

## How it was built

Written with Claude Code as my pair, the same way I build the production versions. The patterns and the failure stories come from my production work; the code here is a clean rebuild.

## License

MIT

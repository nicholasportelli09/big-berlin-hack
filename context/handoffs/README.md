# Handoffs

One file per finished chunk or ended session: `YYYY-MM-DD-HHMM-<lane>.md`. Newest first when reading.
Any agent picking up a lane reads that lane's latest handoff before doing anything.

## Template

```md
# <lane> — <date time> — <person / agent>

**Branch:** lane/<name> @ <short sha>
**Done:** what now works (be concrete; how to see it)
**Not done / broken:** what is half-finished, known bugs
**Next step:** the single next thing to do
**Gotchas:** anything that cost time and would cost the next agent time too
```

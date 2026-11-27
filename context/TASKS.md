# Tasks and lanes

Claim a row before you start (edit, commit, push to `main` straight away so others see it).
Status: `todo` · `doing` · `review` · `done` · `blocked`.

## Lanes (who owns which paths)

| Lane | Person + agent | Branch | Owns (paths) |
|---|---|---|---|
| frontend | _name / agent_ | `lane/frontend` | `app/**/page.tsx`, `app/**/layout.tsx`, `components/`, `styles/`, `public/` |
| backend | _name / agent_ | `lane/backend` | `app/api/`, `lib/server/`, `supabase/`, `db/` |
| ai | _name / agent_ | `lane/ai` | `lib/ai/`, `prompts/` |
| pitch | _name / agent_ | `lane/pitch` | `pitch/`, `docs/` |

Rename or add lanes freely; just keep the paths from overlapping.

## Board

| Task | Lane | Owner | Status | Notes |
|---|---|---|---|---|
| Fill in `context/BRIEF.md` | — | _anyone_ | todo | |
| Agree `context/CONTRACT.md` before splitting | — | _anyone_ | todo | |
| Scaffold the app on `main` | — | _anyone_ | todo | |

# Contract between lanes

Agree this on `main` **before** lanes split, so frontend and backend can build against it in parallel.
Change it only in a small commit to `main`, and note the change in `context/DECISIONS.md`.

## Data shapes

```ts
// example — replace
type Item = {
  id: string;
  title: string;
  createdAt: string; // ISO 8601
};
```

## API routes

| Method | Path | Request | Response | Errors |
|---|---|---|---|---|
| GET | `/api/items` | — | `{ items: Item[] }` | `500 { error }` |

## Environment variables

Names only (values go in `.env.local`, never in git). Keep `.env.example` in sync.

| Name | Used by | Where to get it |
|---|---|---|
| _example_ `OPENAI_API_KEY` | ai lane | team password manager / sponsor booth |

# API conventions

The rules every endpoint follows, so a client can read one list, page one feed or handle one
error and know how all the others work. The exact routes and fields are in
[`contract/openapi.json`](../contract/openapi.json) (also at http://127.0.0.1:8000/docs while the
backend runs); [CONTRIBUTING](../CONTRIBUTING.md#when-the-api-changes) says how to update it.

## Requests

- **Paths** are plural nouns in kebab-case (`/box-sets/{set_id}/releases`). Your own things
  are under `/users/me/` (`/users/me/analyses`, `/users/me/shared-copies`). `/analysis` is
  the one singular collection, left as it is: renaming it changes four routes and no behaviour.
- **Reading** is `GET`. **Writing** is `POST` to create, `PATCH` to change part of something,
  `PUT` to set it whole (a bookmark, a vote, a share level) and `DELETE` to remove it.
- **Actions** that are not one of those are `POST` to a verb under the resource:

  | Action | Why it is not a plain write |
  |---|---|
  | `POST /analysis` | reads an uploaded image; saving it is a side effect |
  | `POST /box-sets/merge` | builds a new copy from two others |
  | `POST /box-sets/{set_id}/changes/{change_id}/revert` | records a new change that undoes an old one; the old one stays in the log |
  | `POST /corrections/{correction_id}/review` | a decision, made once |
  | `POST /tablets/{slug}/edition-override/clear` | takes the override away, but needs a reason, and a `DELETE` with a body is badly supported |
  | `POST /notifications/read`, `POST /glyphs/seen` | mark notifications read, or a glyph seen, for you |
  | `POST /glyphs/sketch`, `POST /glyphs/{sign}/occurrences/search` | search by a drawing or a crop, too large for a query string |
  | `POST /tablets/download` | starts the server's download of the corpus (admins); `GET` polls it, 202 then 409 while it runs |
  | `POST /users/register`, `/users/login`, `/users/logout` | start or end a session |

- **Votes.** A tablet vote is `PUT /tablets/{slug}/vote` with the release you back, and
  `DELETE` to withdraw it. A discussion vote is one `PUT` that sets `value` to `1`, `0` or
  `-1`, where `0` is no vote.
- **Logging in** sets the HttpOnly `ase_session` cookie and returns a `csrf_token`. Every
  write sends it back in the `X-CSRF-Token` header. See [security](security.md).

## Lists

Every list is an object with the entries in `items`, never a bare array:

```json
{ "items": [ ... ] }
```

so a list can gain a field (a total, a cursor, a hint) without breaking a client. There are
two ways to page one.

**Offset pages**, for lists you jump around in or count: `/tablets`, `/admin/users`, the
four `/queues/*`, a glyph's occurrences and the sequence search. They take `limit` and
`offset`, and give the number of entries in all pages:

```json
{ "items": [ ... ], "total": 412 }
```

The sequence search pages tablets and counts two things, so it gives `total_tablets` (the
total for its pages) and `total_hits`.

**Cursor pages**, for feeds ordered by time, where new entries would shift an offset:
discussions, your analyses, notifications, a copy's change log, a glyph's comments and the
mention suggestions. They take `limit` and `cursor`, and give the cursor for the next page,
or `null` on the last one:

```json
{ "items": [ ... ], "next_cursor": 2817 }
```

Send `next_cursor` back as `cursor` unchanged; it is opaque, and may be a number or a
string. An invalid cursor is refused with 422.

**Short lists** come whole, without paging: a discussion's comments, an analysis's comments
and corrections, an edition's releases and the sign catalogue. Four are capped: the comments
on a copy (500, the newest), the review queue (200), the copies shared with you (200) and a
user search (10).

## Errors

Errors are JSON with a `detail` that can be shown to the user as it is:

```json
{ "detail": "Discussion not found." }
```

| Status | Meaning |
|---|---|
| 401 | not logged in, or the session ended |
| 403 | logged in, but not allowed (or the CSRF token is missing) |
| 404 | not found, or not yours to see |
| 409 | someone changed it first, or it was already done (a copy's conflict body says what is there now) |
| 413 | the upload is too large |
| 422 | the request is invalid; see below |
| 429 | too many requests; wait and try again |
| 503 | the database or a model is unavailable |

A request that fails validation gets FastAPI's 422 body, where `detail` is a list with one
entry per invalid field; other 422s have a string. The frontend handles both
(`responseDetail` in `frontend/src/api.js`). A 429 says in `Retry-After` how many seconds to
wait.

## Exports

`/corrections/export`, `/admin/export/corrections` (and `.zip`) and
`/editions/{release_id}/export.{fmt}` are files to download, not lists, so they keep the
formats documented in [corrections](corrections.md) and [editions](editions.md).

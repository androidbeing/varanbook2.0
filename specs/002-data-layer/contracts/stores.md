# Contract: the stores

`app/stores/interfaces.py` describes each operation beside its signature, so that the two cannot drift
apart. This page has the rules that hold for all of them. The suites in `tests/stores/` run on every
version of the stores, so a new database is ready when they pass on it.

## Which centre

- Every store is created with a `Scope`. Reads outside it find nothing. Writes outside it, and
  operations that need all centres, raise `OutsideScope`.
- `tests/stores/test_separation.py` tries each operation from another centre, and
  `tests/test_centre_separation.py` each address of the server. Both fail when one is left out.
- `tests/test_architecture.py` lists where the server may use `Scope.all_centres()`.

## What must be unique

Creating or changing one of these raises `NotUnique` when the value is in use:

| Record | Unique |
| --- | --- |
| Centre | Slug |
| Account | Email. Phone |
| Profile | One per account |
| Partner preference | One per profile |
| Interest | One from a sender to a recipient |
| Plan | Name |
| Centre's own price | One per centre and plan |
| Membership | One active per member and centre |
| Block | One from a member to another |
| Device | Token. It moves to whoever registered it last, so this never raises |

## All or nothing

| | SQL | Data Store |
| --- | --- | --- |
| The request fails | The database undoes everything | The server takes its changes back, in reverse order |
| The server itself stops midway | Same | Changes stay. Records are saved in an order that harms nobody, and `repair()` cleans up daily |
| Two requests at once | Neither sees the other's unsaved changes | Each change is visible at once |

- `uow.savepoint()` undoes only the changes made inside it.
- Nothing may depend on two records changing at the same moment. Use a unique field to decide who wins.

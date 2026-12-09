# Proof-of-concept tests

These files are manual experiments for external integrations and new approaches.
They are **not** automated regression tests.

The POC suite is intentionally excluded from pytest discovery. Run individual
scripts explicitly only when the required external service and credentials are
available.

Example direct run:

```bash
env/bin/python tests/poc/test_crud_vectorized_location.py
```

Before running the vector-location POC, edit `DB_DSN` in the script and use a
dedicated test database with pgvector and PostGIS.

Do not remove or merge POC files into the maintained test suite without a
product requirement and stable contract for the feature.

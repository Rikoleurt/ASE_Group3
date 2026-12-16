"""Use cases the routes call: they read and change data through the data controllers and report
failure with the errors in services/errors.py, never with HTTP types. main.py turns those errors
into responses."""

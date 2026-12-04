# Widget Service

Widget Service exposes a small HTTP API for managing widgets. It is written for teams that need
a dependable, boring service they can extend without reading the whole repository first.

## Running it

Install Python 3.11 or newer, then start the service from a checkout. Configuration lives in
environment variables documented in the example environment file. The service listens on port
8080 by default and stores state on disk under the data directory.

# Widget Service

Widget Service exposes a small HTTP API for managing widgets. It is written for teams that need
a dependable, boring service they can extend without reading the whole repository first.

## Running it

Install Python 3.11 or newer, then start the service from a checkout. Configuration lives in
environment variables documented in the example environment file. The service listens on port
8080 by default and stores state on disk under the data directory.

## Before the first release

1. Choose a license and add a `LICENSE` file. The owner makes this choice; no tool makes it.
2. Turn on private vulnerability reporting in the repository settings.
